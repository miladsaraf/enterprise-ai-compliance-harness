from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from compliance_harness.config import BUNDLE_API_VERSION, PolicyConfig
from compliance_harness.core.classifier import RiskClassifier
from compliance_harness.core.exceptions import ConfigError
from compliance_harness.plugins import RulePluginRegistry


class BundleMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = "enterprise-ai-compliance-harness"
    version: str = "1.0.0"
    description: str | None = None


class PolicyBundle(BaseModel):
    """Versioned policy bundle envelope. JSON Schema is available via PolicyBundle.model_json_schema()."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    api_version: str = Field(default=BUNDLE_API_VERSION, alias="apiVersion")
    kind: str = "PolicyBundle"
    metadata: BundleMetadata = Field(default_factory=BundleMetadata)
    spec: dict[str, Any] = Field(default_factory=dict)

    def to_policy(self) -> PolicyConfig:
        data = dict(self.spec)
        data.setdefault("policy_version", self.metadata.version)
        try:
            return PolicyConfig(**data)
        except ValidationError as exc:
            raise ConfigError(str(exc)) from exc


def _is_bundle(data: dict[str, Any]) -> bool:
    return any(key in data for key in ("apiVersion", "kind", "spec"))


def load_policy_file(path: str | Path) -> PolicyConfig:
    """Validate and load a flat policy config or a PolicyBundle file into an effective PolicyConfig."""
    config_path = Path(path)
    if not config_path.is_file():
        raise ConfigError(f"policy file not found: {config_path}")
    try:
        data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"cannot parse {config_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"policy file root must be a mapping: {config_path}")
    if _is_bundle(data):
        try:
            bundle = PolicyBundle.model_validate(data)
            if bundle.api_version != BUNDLE_API_VERSION or bundle.kind != "PolicyBundle":
                raise ConfigError(
                    f"unsupported policy bundle: expected apiVersion '{BUNDLE_API_VERSION}' and kind 'PolicyBundle'"
                )
        except ValidationError as exc:
            raise ConfigError(str(exc)) from exc
    return PolicyConfig.load(config_path)


def build_bundle_document(policy: PolicyConfig) -> dict[str, Any]:
    """Serialize an effective policy as a versioned PolicyBundle document."""
    return {
        "apiVersion": BUNDLE_API_VERSION,
        "kind": "PolicyBundle",
        "metadata": {
            "name": policy.system.name,
            "version": policy.policy_version,
            "description": policy.system.description,
        },
        "spec": policy.digest_payload(),
    }


def policy_diff(old: PolicyConfig, new: PolicyConfig) -> list[dict[str, Any]]:
    """Structured diff of two effective policies over policy-hashed fields."""
    changes: list[dict[str, Any]] = []
    _diff_values(old.digest_payload(), new.digest_payload(), "", changes)
    return changes


def _diff_values(old: Any, new: Any, path: str, out: list[dict[str, Any]]) -> None:
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(set(old) | set(new)):
            child = f"{path}.{key}" if path else key
            if key not in old:
                out.append({"path": child, "change": "added", "old": None, "new": new[key]})
            elif key not in new:
                out.append({"path": child, "change": "removed", "old": old[key], "new": None})
            else:
                _diff_values(old[key], new[key], child, out)
    elif old != new:
        out.append({"path": path or "$", "change": "changed", "old": old, "new": new})


class TenantPolicyRegistry:
    """Resolves the effective policy and classifier for a tenant (base policy + tenant override)."""

    def __init__(self, base: PolicyConfig, *, plugins: RulePluginRegistry | None = None) -> None:
        self._base = base
        self._plugins = plugins
        self._cache: dict[str, tuple[PolicyConfig, RiskClassifier]] = {}

    @property
    def base(self) -> PolicyConfig:
        return self._base

    def policy_for(self, tenant_id: str | None) -> PolicyConfig:
        return self.resolve(tenant_id)[0]

    def classifier_for(self, tenant_id: str | None) -> RiskClassifier:
        return self.resolve(tenant_id)[1]

    def resolve(self, tenant_id: str | None) -> tuple[PolicyConfig, RiskClassifier]:
        key = tenant_id or "default"
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        base = self._base
        if key in base.tenant_overrides:
            override = base.tenant_overrides[key]
            data = base.model_dump(mode="python")
            # The effective tenant policy already has its override applied; keep it flat for hashing.
            data["tenant_overrides"] = {}
            removed = set(override.disabled_rule_ids)
            rules = [rule for rule in data["rules"] if rule["id"] not in removed]
            rules.extend(rule.model_dump() for rule in override.extra_rules)
            data["rules"] = rules
            merged_fail = dict(base.fail_mode_by_risk)
            merged_fail.update(override.fail_mode_by_risk)
            data["fail_mode_by_risk"] = merged_fail
            policy = PolicyConfig(**data)
        else:
            policy = base
        classifier = RiskClassifier(
            policy.rules,
            default_risk_level=policy.default_risk_level,
            default_legal_reference=policy.default_legal_reference,
            plugins=self._plugins,
        )
        self._cache[key] = (policy, classifier)
        return policy, classifier
