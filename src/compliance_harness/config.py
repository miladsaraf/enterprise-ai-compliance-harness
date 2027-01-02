from __future__ import annotations

import copy
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

RiskLevel = Literal["prohibited", "high_risk", "limited_risk", "minimal_risk"]
FailMode = Literal["open", "closed"]
ToolDecision = Literal["ALLOW", "BLOCK", "REQUIRE_APPROVAL"]
SystemRole = Literal["provider", "deployer", "importer", "distributor"]

RISK_ORDER: tuple[RiskLevel, ...] = ("minimal_risk", "limited_risk", "high_risk", "prohibited")
SUPPORTED_LOCALES: tuple[str, ...] = ("de", "en", "fr")

DEFAULT_FAIL_MODES: dict[RiskLevel, FailMode] = {
    "prohibited": "closed",
    "high_risk": "closed",
    "limited_risk": "open",
    "minimal_risk": "open",
}

DEFAULT_APPROVAL_RISKS: list[RiskLevel] = ["high_risk"]


class ServiceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    host: str = "127.0.0.1"
    port: int = 8080
    database_url: str = "sqlite+aiosqlite:///./data/harness.db"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"])
    log_level: str = "INFO"


class AuthConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["disabled", "required"] = "disabled"
    header_name: str = "x-api-key"


class RateLimitConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    requests_per_minute: int = Field(default=120, ge=1)
    burst: int = Field(default=30, ge=1)
    # 'memory' is the zero-setup single-process default. 'redis' shares one quota across replicas.
    backend: Literal["memory", "redis"] = "memory"
    redis_url: str = "redis://127.0.0.1:6379/0"
    redis_key_prefix: str = "aih:ratelimit:"
    redis_timeout_seconds: float = Field(default=2.0, gt=0.0)

    @model_validator(mode="after")
    def _validate_redis(self) -> RateLimitConfig:
        if self.backend == "redis" and not self.redis_url.startswith(("redis://", "rediss://", "unix://")):
            raise ValueError("rate_limit.redis_url must use redis://, rediss:// or unix://")
        return self


class WebhookConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    urls: list[str] = Field(default_factory=list)
    secret_env: str = "AIH_WEBHOOK_SIGNING_KEY"
    timeout_seconds: float = Field(default=5.0, gt=0.0)
    max_retries: int = Field(default=2, ge=0, le=5)
    events: list[str] = Field(
        default_factory=lambda: ["art5.blocked", "hitl.pending", "audit.tamper_detected"]
    )

    @property
    def signing_key(self) -> str | None:
        return os.environ.get(self.secret_env) or None

    @field_validator("urls")
    @classmethod
    def _validate_urls(cls, value: list[str]) -> list[str]:
        for url in value:
            if not url.startswith(("http://", "https://")):
                raise ValueError(f"webhook url must use http or https: {url}")
        return value


class UpstreamConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_url: str = ""
    api_key_env: str = "OPENAI_API_KEY"
    default_model: str = "gpt-4o-mini"
    timeout_seconds: float = 60.0

    @property
    def api_key(self) -> str | None:
        return os.environ.get(self.api_key_env) or None


class AuditConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    store_content: bool = False
    signing_key_env: str = "AIH_AUDIT_SIGNING_KEY"

    @property
    def signing_key(self) -> str | None:
        return os.environ.get(self.signing_key_env) or None


class AdapterToggle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    fail_mode: FailMode = "closed"


class PIIConfig(AdapterToggle):
    region: str = "EU"
    restore_in_response: bool = True


class RAGConfig(AdapterToggle):
    min_score: float = Field(default=0.65, ge=0.0, le=1.0)
    require_citations: bool = True
    block_on_injection: bool = True


class HITLConfig(AdapterToggle):
    directory: str = "./data/approvals"
    audit_path: str | None = "./data/approvals/audit.jsonl"
    timeout_seconds: float = Field(default=300.0, ge=0.0)
    poll_seconds: float = Field(default=0.2, gt=0.0)
    approval_required_risks: list[RiskLevel] = Field(default_factory=lambda: list(DEFAULT_APPROVAL_RISKS))
    signing_key_env: str | None = None

    @property
    def signing_key(self) -> str | None:
        if not self.signing_key_env:
            return None
        return os.environ.get(self.signing_key_env) or None


class PQCConfig(AdapterToggle):
    scan_root: str = "."
    ignore_dirs: list[str] = Field(default_factory=lambda: [".git", ".venv", "data", "node_modules"])


class EdgeConfig(AdapterToggle):
    mode: str = "balanced"


class AdaptersConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pii: PIIConfig = Field(default_factory=PIIConfig)
    rag: RAGConfig = Field(default_factory=RAGConfig)
    hitl: HITLConfig = Field(default_factory=HITLConfig)
    pqc: PQCConfig = Field(default_factory=PQCConfig)
    edge: EdgeConfig = Field(default_factory=EdgeConfig)


class SystemConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = "Enterprise AI Compliance Harness"
    role: SystemRole = "provider"
    description: str = "Runtime enforcement and evidence layer for the EU AI Act and GDPR."


class ToolPolicyRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tool_pattern: str
    decision: ToolDecision
    risk_level: RiskLevel = "high_risk"
    reason: str = ""
    legal_reference: str | None = None

    @field_validator("id")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        if not value or not value.replace("_", "").replace("-", "").isalnum():
            raise ValueError("tool rule id must contain only letters, digits, '_' or '-'")
        return value


class ToolsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    default_decision: ToolDecision = "ALLOW"
    high_risk_decision: ToolDecision = "REQUIRE_APPROVAL"
    rules: list[ToolPolicyRule] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_rules(self) -> ToolsConfig:
        seen: set[str] = set()
        for rule in self.rules:
            if rule.id in seen:
                raise ValueError(f"duplicate tool rule id: {rule.id}")
            seen.add(rule.id)
            try:
                re.compile(rule.tool_pattern, re.IGNORECASE)
            except re.error as exc:
                raise ValueError(f"invalid regex in tool rule '{rule.id}': {exc}") from exc
        return self


class ClassificationRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    risk_level: RiskLevel
    category: str
    legal_reference: str
    description: str = ""
    patterns: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)

    @field_validator("id")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        if not value or not value.replace("_", "").replace("-", "").isalnum():
            raise ValueError("rule id must contain only letters, digits, '_' or '-'")
        return value

    @model_validator(mode="after")
    def _validate_matchers(self) -> ClassificationRule:
        if not self.patterns and not self.keywords:
            raise ValueError(f"rule '{self.id}' needs at least one pattern or keyword")
        for pattern in self.patterns:
            try:
                re.compile(pattern, re.IGNORECASE)
            except re.error as exc:
                raise ValueError(f"invalid regex in rule '{self.id}': {exc}") from exc
        return self


class ExceptionRecord(BaseModel):
    """Documented Art. 6(3) exception: records why a use case is not high-risk despite Annex III."""

    model_config = ConfigDict(extra="forbid")

    id: str
    system_or_purpose: str
    justification: str
    legal_basis: str = "Art. 6(3) Regulation (EU) 2024/1689"
    approved_by: str
    date: str
    rule_ids: list[str] = Field(default_factory=list)
    active: bool = True


class TenantPolicyOverride(BaseModel):
    """Per-tenant policy overlay: extra rules, disabled base rules, fail-mode overrides."""

    model_config = ConfigDict(extra="forbid")

    extra_rules: list[ClassificationRule] = Field(default_factory=list)
    disabled_rule_ids: list[str] = Field(default_factory=list)
    fail_mode_by_risk: dict[RiskLevel, FailMode] = Field(default_factory=dict)


class Purpose(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    risk_level: RiskLevel
    legal_basis: str
    requires_dpia: bool = False
    human_oversight: bool = False
    data_categories: list[str] = Field(default_factory=list)
    name: dict[str, str]
    description: dict[str, str]

    @field_validator("id")
    @classmethod
    def _validate_id(cls, value: str) -> str:
        if not value or not value.replace("_", "").replace("-", "").isalnum():
            raise ValueError("purpose id must contain only letters, digits, '_' or '-'")
        return value

    def localized_name(self, locale: str, fallback_locale: str = "de") -> str:
        return self.name.get(locale) or self.name.get(fallback_locale) or next(iter(self.name.values()), self.id)

    def localized_description(self, locale: str, fallback_locale: str = "de") -> str:
        return (
            self.description.get(locale)
            or self.description.get(fallback_locale)
            or next(iter(self.description.values()), "")
        )


class TransparencyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    disclosures: dict[str, str]
    synthetic_notice: dict[str, str] = Field(default_factory=dict)
    stream_final_marker: bool = True


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


BUNDLE_API_VERSION = "compliance.miladsaraf.com/v1"
_CONFIG_FIELDS = frozenset(
    {
        "policy_version",
        "default_locale",
        "supported_locales",
        "default_risk_level",
        "default_legal_reference",
        "fail_mode_by_risk",
        "rules",
        "purposes",
        "transparency",
        "adapters",
        "service",
        "upstream",
        "audit",
        "system",
        "tools",
        "tenant_overrides",
        "exceptions",
        "auth",
        "rate_limit",
        "webhooks",
    }
)


def unwrap_bundle_data(data: dict[str, Any]) -> dict[str, Any]:
    """Accept either a flat config mapping or a versioned PolicyBundle envelope (apiVersion/kind/spec)."""
    from compliance_harness.core.exceptions import ConfigError

    if not any(key in data for key in ("apiVersion", "kind", "spec")):
        return data
    api_version = data.get("apiVersion")
    kind = data.get("kind")
    if api_version != BUNDLE_API_VERSION or kind != "PolicyBundle":
        raise ConfigError(
            f"unsupported policy bundle: expected apiVersion '{BUNDLE_API_VERSION}' and kind 'PolicyBundle'"
        )
    spec = data.get("spec")
    if not isinstance(spec, dict):
        raise ConfigError("policy bundle spec must be a mapping")
    metadata = data.get("metadata") or {}
    if not isinstance(metadata, dict):
        raise ConfigError("policy bundle metadata must be a mapping")
    unwrapped = copy.deepcopy(spec)
    version = metadata.get("version")
    if isinstance(version, str) and version:
        unwrapped.setdefault("policy_version", version)
    return unwrapped


def apply_env_overrides(data: dict[str, Any]) -> dict[str, Any]:
    """Overlay AIH_* environment variables on loaded YAML data (AIH_SERVICE__PORT maps to service.port)."""
    merged = copy.deepcopy(data)
    for env_key, env_value in os.environ.items():
        if not env_key.startswith("AIH_") or env_key == "AIH_CONFIG":
            continue
        parts = [part.lower() for part in env_key[len("AIH_") :].split("__") if part]
        if not parts or parts[0] not in _CONFIG_FIELDS:
            continue
        node: dict[str, Any] = merged
        for index, part in enumerate(parts[:-1]):
            child = node.get(part)
            if child is None:
                child = {}
                node[part] = child
            if not isinstance(child, dict):
                break
            node = child
            if index == len(parts) - 2:
                node[parts[-1]] = env_value
        else:
            if len(parts) == 1:
                merged[parts[0]] = env_value
    return merged


class PolicyConfig(BaseSettings):
    """Complete runtime policy. Every compliance-relevant field feeds the policy SHA-256 hash."""

    model_config = SettingsConfigDict(env_prefix="AIH_", env_nested_delimiter="__", extra="ignore")

    policy_version: str = "1.0.0"
    default_locale: str = "de"
    supported_locales: list[str] = Field(default_factory=lambda: ["de", "en", "fr"])
    default_risk_level: RiskLevel = "limited_risk"
    default_legal_reference: str = "Art. 50(1) Regulation (EU) 2024/1689"
    fail_mode_by_risk: dict[RiskLevel, FailMode] = Field(default_factory=lambda: dict(DEFAULT_FAIL_MODES))

    rules: list[ClassificationRule] = Field(default_factory=list)
    purposes: list[Purpose] = Field(default_factory=list)
    transparency: TransparencyConfig
    adapters: AdaptersConfig = Field(default_factory=AdaptersConfig)
    service: ServiceConfig = Field(default_factory=ServiceConfig)
    upstream: UpstreamConfig = Field(default_factory=UpstreamConfig)
    audit: AuditConfig = Field(default_factory=AuditConfig)
    system: SystemConfig = Field(default_factory=SystemConfig)
    tools: ToolsConfig = Field(default_factory=ToolsConfig)
    auth: AuthConfig = Field(default_factory=AuthConfig)
    rate_limit: RateLimitConfig = Field(default_factory=RateLimitConfig)
    webhooks: WebhookConfig = Field(default_factory=WebhookConfig)
    tenant_overrides: dict[str, TenantPolicyOverride] = Field(default_factory=dict)
    exceptions: list[ExceptionRecord] = Field(default_factory=list)

    @field_validator("supported_locales")
    @classmethod
    def _validate_locales(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("at least one locale is required")
        unknown = sorted(set(value) - set(SUPPORTED_LOCALES))
        if unknown:
            raise ValueError(f"unsupported locales: {', '.join(unknown)}")
        return list(dict.fromkeys(value))

    @field_validator("fail_mode_by_risk")
    @classmethod
    def _complete_fail_modes(cls, value: dict[RiskLevel, FailMode]) -> dict[RiskLevel, FailMode]:
        merged: dict[RiskLevel, FailMode] = dict(DEFAULT_FAIL_MODES)
        merged.update(value)
        return merged

    @model_validator(mode="after")
    def _validate_consistency(self) -> PolicyConfig:
        if self.default_locale not in self.supported_locales:
            raise ValueError(f"default_locale '{self.default_locale}' is not in supported_locales")
        if self.default_risk_level == "prohibited":
            raise ValueError("default_risk_level cannot be 'prohibited'")
        rule_ids = [rule.id for rule in self.rules]
        duplicates = sorted({rule_id for rule_id in rule_ids if rule_ids.count(rule_id) > 1})
        if duplicates:
            raise ValueError(f"duplicate rule ids: {', '.join(duplicates)}")
        purpose_ids = [purpose.id for purpose in self.purposes]
        duplicates = sorted({purpose_id for purpose_id in purpose_ids if purpose_ids.count(purpose_id) > 1})
        if duplicates:
            raise ValueError(f"duplicate purpose ids: {', '.join(duplicates)}")
        base_ids = set(rule_ids)
        for tenant_id, override in self.tenant_overrides.items():
            extra_ids = [rule.id for rule in override.extra_rules]
            duplicates = sorted({rule_id for rule_id in extra_ids if extra_ids.count(rule_id) > 1})
            if duplicates:
                raise ValueError(f"duplicate tenant rule ids for '{tenant_id}': {', '.join(duplicates)}")
            collisions = sorted(base_ids.intersection(extra_ids))
            if collisions:
                raise ValueError(f"tenant '{tenant_id}' redefines base rule ids: {', '.join(collisions)}")
        return self

    @property
    def policy_hash(self) -> str:
        payload = json.dumps(self.digest_payload(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def digest_payload(self) -> dict[str, Any]:
        """Policy-relevant sections only. Operational settings and secrets never enter the hash."""
        return {
            "policy_version": self.policy_version,
            "default_locale": self.default_locale,
            "supported_locales": sorted(self.supported_locales),
            "default_risk_level": self.default_risk_level,
            "default_legal_reference": self.default_legal_reference,
            "fail_mode_by_risk": dict(sorted(self.fail_mode_by_risk.items())),
            "rules": [rule.model_dump() for rule in sorted(self.rules, key=lambda rule: rule.id)],
            "purposes": [purpose.model_dump() for purpose in sorted(self.purposes, key=lambda p: p.id)],
            "transparency": self.transparency.model_dump(),
            "adapters": self.adapters.model_dump(),
            "audit": self.audit.model_dump(),
            "system": self.system.model_dump(),
            "tools": self.tools.model_dump(),
            "tenant_overrides": {key: value.model_dump() for key, value in sorted(self.tenant_overrides.items())},
            "exceptions": [record.model_dump() for record in sorted(self.exceptions, key=lambda item: item.id)],
        }

    def purpose(self, purpose_id: str) -> Purpose | None:
        return next((purpose for purpose in self.purposes if purpose.id == purpose_id), None)

    def fail_mode_for(self, risk_level: RiskLevel) -> FailMode:
        return self.fail_mode_by_risk[risk_level]

    @classmethod
    def load(cls, path: str | Path | None = None, overrides: dict[str, Any] | None = None) -> PolicyConfig:
        from compliance_harness.core.exceptions import ConfigError

        config_path = Path(path) if path is not None else Path(os.environ.get("AIH_CONFIG", "config.yaml"))
        if not config_path.is_file():
            raise ConfigError(f"configuration file not found: {config_path}")
        try:
            data = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as exc:
            raise ConfigError(f"cannot parse {config_path}: {exc}") from exc
        if not isinstance(data, dict):
            raise ConfigError(f"configuration root must be a mapping: {config_path}")
        data = unwrap_bundle_data(data)
        if overrides:
            data = _deep_merge(data, overrides)
        data = apply_env_overrides(data)
        try:
            return cls(**data)
        except ValidationError as exc:
            raise ConfigError(str(exc)) from exc
