from __future__ import annotations

from collections.abc import Sequence
from types import SimpleNamespace
from typing import Any

import pytest

from compliance_harness.config import PolicyConfig
from compliance_harness.core.classifier import RiskClassifier
from compliance_harness.plugins import (
    PluginRuleMatch,
    RulePluginRegistry,
    load_entry_point_plugins,
)
from compliance_harness.services.policy_bundle import TenantPolicyRegistry


class KeywordPlugin:
    plugin_id = "custom-keywords"

    def evaluate(self, text: str) -> Sequence[PluginRuleMatch]:
        if "secret project" in text.lower():
            return (
                PluginRuleMatch(
                    rule_id="custom_secret_project",
                    risk_level="high_risk",
                    category="custom_governance",
                    legal_reference="Internal AI Governance Policy §4",
                    description="Custom rule for classified projects.",
                    matched_terms=("secret project",),
                ),
            )
        return ()


class ExplodingPlugin:
    plugin_id = "exploding"

    def evaluate(self, text: str) -> Sequence[PluginRuleMatch]:
        raise RuntimeError("plugin failure")


class MalformedPlugin:
    plugin_id = "malformed"

    def evaluate(self, text: str) -> Sequence[Any]:
        return (
            {"rule_id": "dict_not_allowed"},
            PluginRuleMatch(
                rule_id="INVALID ID",
                risk_level="high_risk",
                category="custom",
                legal_reference="none",
            ),
            PluginRuleMatch(
                rule_id="bad_risk",
                risk_level="unknown",  # type: ignore[arg-type]
                category="custom",
                legal_reference="none",
            ),
            "not a match",
        )


def _classifier(settings: PolicyConfig, plugins: RulePluginRegistry) -> RiskClassifier:
    return RiskClassifier(
        settings.rules,
        default_risk_level=settings.default_risk_level,
        default_legal_reference=settings.default_legal_reference,
        plugins=plugins,
    )


def test_registry_validates_and_unregisters_plugins() -> None:
    registry = RulePluginRegistry()
    plugin = KeywordPlugin()
    registry.register(plugin)
    assert registry.plugin_ids == ("custom-keywords",)
    assert len(registry) == 1
    with pytest.raises(ValueError, match="already registered"):
        registry.register(plugin)
    with pytest.raises(ValueError, match="plugin_id"):
        registry.register(SimpleNamespace(plugin_id="Bad ID", evaluate=lambda text: ()))  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="evaluate"):
        registry.register(SimpleNamespace(plugin_id="no-evaluate"))  # type: ignore[arg-type]
    assert registry.unregister("custom-keywords") is True
    assert registry.unregister("custom-keywords") is False
    assert not registry


def test_classifier_merges_plugin_matches_and_escalates_risk() -> None:
    settings = PolicyConfig.load("config.yaml")
    registry = RulePluginRegistry()
    registry.register(KeywordPlugin())
    classifier = _classifier(settings, registry)
    result = classifier.classify("Please summarise the secret project plan for the team.")
    assert result.default_applied is False
    assert result.risk_level == "high_risk"
    assert "custom_secret_project" in result.rule_ids
    assert "Internal AI Governance Policy §4" in result.legal_references
    plugin_match = next(match for match in result.matches if match.rule_id == "custom_secret_project")
    assert plugin_match.matched_terms == ("secret project",)
    # Without the plugin, the same text falls back to the limited-risk default.
    baseline = _classifier(settings, RulePluginRegistry()).classify("Please summarise the secret project plan for the team.")
    assert baseline.risk_level == "limited_risk"
    assert baseline.default_applied is True


def test_plugin_can_raise_risk_to_prohibited() -> None:
    settings = PolicyConfig.load("config.yaml")

    class ProhibitedPlugin:
        plugin_id = "prohibited-extension"

        def evaluate(self, text: str) -> Sequence[PluginRuleMatch]:
            if "forbidden practice" in text.lower():
                return (
                    PluginRuleMatch(
                        rule_id="custom_prohibited_practice",
                        risk_level="prohibited",
                        category="custom_prohibited",
                        legal_reference="Art. 5(1) Regulation (EU) 2024/1689",
                    ),
                )
            return ()

    registry = RulePluginRegistry()
    registry.register(ProhibitedPlugin())
    result = _classifier(settings, registry).classify("This is a forbidden practice request.")
    assert result.risk_level == "prohibited"
    assert result.rule_ids == ["custom_prohibited_practice"]


def test_broken_and_malformed_plugins_fail_safely_without_breaking_yaml_rules() -> None:
    settings = PolicyConfig.load("config.yaml")
    registry = RulePluginRegistry()
    registry.register(KeywordPlugin())
    registry.register(ExplodingPlugin())
    registry.register(MalformedPlugin())
    classifier = _classifier(settings, registry)
    result = classifier.classify("Rank these candidates for our hiring decision: Alice, Bob. Secret project.")
    assert result.risk_level == "high_risk"
    assert "annex3_employment" in result.rule_ids
    assert "custom_secret_project" in result.rule_ids
    assert "dict_not_allowed" not in result.rule_ids
    assert "bad_risk" not in result.rule_ids
    assert "INVALID ID" not in result.rule_ids
    # Built-in YAML rule IDs are never replaced by plugin matches.
    class CollidingPlugin:
        plugin_id = "colliding"

        def evaluate(self, text: str) -> Sequence[PluginRuleMatch]:
            return (
                PluginRuleMatch(
                    rule_id="annex3_credit",
                    risk_level="prohibited",
                    category="other",
                    legal_reference="Other",
                ),
            )

    registry.register(CollidingPlugin())
    collided = classifier.classify("Evaluate the credit score for this applicant.")
    credit_match = next(match for match in collided.matches if match.rule_id == "annex3_credit")
    assert credit_match.risk_level == "high_risk"
    assert collided.risk_level == "high_risk"


def test_tenant_policy_registry_forwards_plugins() -> None:
    settings = PolicyConfig.load("config.yaml")
    registry = RulePluginRegistry()
    registry.register(KeywordPlugin())
    policies = TenantPolicyRegistry(settings, plugins=registry)
    classifier = policies.classifier_for("default")
    assert "custom_secret_project" in classifier.classify("secret project").rule_ids
    assert policies.resolve("default")[1] is classifier


def test_entry_point_discovery_isolates_broken_plugins(monkeypatch: pytest.MonkeyPatch) -> None:
    class GoodFactoryPlugin:
        plugin_id = "factory-plugin"

        def evaluate(self, text: str) -> Sequence[PluginRuleMatch]:
            return ()

    class BrokenLoad:
        name = "broken-load"

        def load(self) -> Any:
            raise ImportError("missing optional dependency")

    class BrokenFactory:
        name = "broken-factory"

        def load(self) -> Any:
            def factory() -> Any:
                raise RuntimeError("cannot build")

            return factory

    class NotAPlugin:
        name = "not-a-plugin"

        def load(self) -> Any:
            return object()

    entry_points = [
        SimpleNamespace(name="factory", load=lambda: GoodFactoryPlugin),
        BrokenLoad(),
        BrokenFactory(),
        NotAPlugin(),
    ]
    monkeypatch.setattr(
        "compliance_harness.plugins.metadata.entry_points",
        lambda **kwargs: entry_points,
    )
    registry = load_entry_point_plugins()
    assert registry.plugin_ids == ("factory-plugin",)


def test_entry_point_discovery_handles_metadata_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(**kwargs: Any) -> Any:
        raise RuntimeError("metadata unavailable")

    monkeypatch.setattr("compliance_harness.plugins.metadata.entry_points", explode)
    registry = load_entry_point_plugins()
    assert not registry
