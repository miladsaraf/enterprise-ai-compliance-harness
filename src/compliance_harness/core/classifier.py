from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from compliance_harness.config import RISK_ORDER, ClassificationRule, RiskLevel
from compliance_harness.core.exceptions import ConfigError
from compliance_harness.plugins import RulePluginRegistry

_SEVERITY: dict[RiskLevel, int] = {level: index for index, level in enumerate(RISK_ORDER)}


def escalate_risk(left: RiskLevel, right: RiskLevel) -> RiskLevel:
    return left if _SEVERITY[left] >= _SEVERITY[right] else right


@dataclass(frozen=True, slots=True)
class RuleMatch:
    rule_id: str
    risk_level: RiskLevel
    category: str
    legal_reference: str
    description: str
    matched_terms: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "risk_level": self.risk_level,
            "category": self.category,
            "legal_reference": self.legal_reference,
            "description": self.description,
            "matched_terms": list(self.matched_terms),
        }


@dataclass(frozen=True, slots=True)
class ClassificationResult:
    risk_level: RiskLevel
    category: str
    matches: tuple[RuleMatch, ...]
    default_applied: bool
    default_legal_reference: str

    @property
    def rule_ids(self) -> list[str]:
        return [match.rule_id for match in self.matches]

    @property
    def legal_references(self) -> list[str]:
        if not self.matches:
            return [self.default_legal_reference]
        return list(dict.fromkeys(match.legal_reference for match in self.matches))

    def to_dict(self) -> dict[str, Any]:
        return {
            "risk_level": self.risk_level,
            "category": self.category,
            "default_applied": self.default_applied,
            "rule_ids": self.rule_ids,
            "legal_references": self.legal_references,
            "matches": [match.to_dict() for match in self.matches],
        }


class RiskClassifier:
    """Deterministic rule classifier for EU AI Act risk tiers.

    Regex patterns are validated at construction so a broken config fails at startup, not mid-request.
    """

    def __init__(
        self,
        rules: Sequence[ClassificationRule],
        *,
        default_risk_level: RiskLevel = "limited_risk",
        default_category: str = "art50_interactive_ai",
        default_legal_reference: str = "Art. 50(1) Regulation (EU) 2024/1689",
        plugins: RulePluginRegistry | None = None,
    ) -> None:
        if default_risk_level == "prohibited":
            raise ConfigError("default_risk_level cannot be 'prohibited'")
        compiled: list[tuple[ClassificationRule, tuple[re.Pattern[str], ...]]] = []
        for rule in rules:
            try:
                patterns = tuple(re.compile(pattern, re.IGNORECASE) for pattern in rule.patterns)
            except re.error as exc:
                raise ConfigError(f"invalid regex in rule '{rule.id}': {exc}") from exc
            compiled.append((rule, patterns))
        self._rules = tuple(compiled)
        self.default_risk_level = default_risk_level
        self.default_category = default_category
        self.default_legal_reference = default_legal_reference
        self._plugins = plugins

    @property
    def rule_count(self) -> int:
        return len(self._rules)

    def classify(self, text: str) -> ClassificationResult:
        haystack = text or ""
        lowered = haystack.lower()
        matches: list[RuleMatch] = []
        for rule, patterns in self._rules:
            hits: list[str] = []
            for pattern in patterns:
                found = pattern.search(haystack)
                if found and found.group(0).strip():
                    hits.append(found.group(0).strip())
            for keyword in rule.keywords:
                needle = keyword.strip().lower()
                if needle and needle in lowered:
                    hits.append(keyword.strip())
            if hits:
                matches.append(
                    RuleMatch(
                        rule_id=rule.id,
                        risk_level=rule.risk_level,
                        category=rule.category,
                        legal_reference=rule.legal_reference,
                        description=rule.description,
                        matched_terms=tuple(dict.fromkeys(hits)),
                    )
                )
        if self._plugins:
            existing_ids = {match.rule_id for match in matches}
            for plugin_match in self._plugins.evaluate(haystack):
                # Built-in YAML rules take precedence when IDs collide; plugin IDs are still validated.
                if plugin_match.rule_id in existing_ids:
                    continue
                existing_ids.add(plugin_match.rule_id)
                matches.append(
                    RuleMatch(
                        rule_id=plugin_match.rule_id,
                        risk_level=plugin_match.risk_level,
                        category=plugin_match.category,
                        legal_reference=plugin_match.legal_reference,
                        description=plugin_match.description,
                        matched_terms=plugin_match.matched_terms,
                    )
                )
        matches.sort(key=lambda match: (-_SEVERITY[match.risk_level], match.rule_id))
        if not matches:
            return ClassificationResult(
                risk_level=self.default_risk_level,
                category=self.default_category,
                matches=(),
                default_applied=True,
                default_legal_reference=self.default_legal_reference,
            )
        top = matches[0]
        return ClassificationResult(
            risk_level=top.risk_level,
            category=top.category,
            matches=tuple(matches),
            default_applied=False,
            default_legal_reference=self.default_legal_reference,
        )
