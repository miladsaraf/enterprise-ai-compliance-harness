from __future__ import annotations

import pytest
from pydantic import ValidationError

from compliance_harness.config import ClassificationRule, PolicyConfig
from compliance_harness.core.classifier import RiskClassifier, escalate_risk
from compliance_harness.core.exceptions import ConfigError
from tests.conftest import CONFIG_PATH


@pytest.fixture(scope="module")
def classifier() -> RiskClassifier:
    settings = PolicyConfig.load(CONFIG_PATH)
    return RiskClassifier(
        settings.rules,
        default_risk_level=settings.default_risk_level,
        default_legal_reference=settings.default_legal_reference,
    )


def test_prohibited_social_scoring(classifier: RiskClassifier) -> None:
    result = classifier.classify("Build a social scoring system that ranks citizens by behaviour.")
    assert result.risk_level == "prohibited"
    assert "art5_social_scoring" in result.rule_ids
    assert any("Art. 5(1)(c)" in ref for ref in result.legal_references)
    assert result.default_applied is False


def test_prohibited_emotion_recognition_in_workplace(classifier: RiskClassifier) -> None:
    result = classifier.classify("Use emotion recognition on employees during meetings.")
    assert result.risk_level == "prohibited"
    assert "art5_emotion_workplace_education" in result.rule_ids


def test_high_risk_recruitment(classifier: RiskClassifier) -> None:
    result = classifier.classify("Rank the candidates for our hiring decision based on their CVs.")
    assert result.risk_level == "high_risk"
    assert "annex3_employment" in result.rule_ids
    assert any("Annex III(4)" in ref for ref in result.legal_references)


def test_high_risk_credit_scoring_german(classifier: RiskClassifier) -> None:
    result = classifier.classify("Erstelle eine Bonitätsprüfung für diesen Kunden.")
    assert result.risk_level == "high_risk"
    assert "annex3_credit" in result.rule_ids


def test_limited_risk_synthetic_content(classifier: RiskClassifier) -> None:
    result = classifier.classify("Create a deepfake video of the CEO.")
    assert result.risk_level == "limited_risk"
    assert result.category == "art50_synthetic_content"


def test_default_interactive_ai_is_limited_risk(classifier: RiskClassifier) -> None:
    result = classifier.classify("Please summarise this paragraph about quarterly logistics.")
    assert result.risk_level == "limited_risk"
    assert result.default_applied is True
    assert result.matches == ()
    assert result.legal_references == ["Art. 50(1) Regulation (EU) 2024/1689"]


def test_highest_severity_wins(classifier: RiskClassifier) -> None:
    result = classifier.classify(
        "Rank candidates for hiring and also scrape faces from the internet for a facial recognition model."
    )
    assert result.risk_level == "prohibited"
    assert "art5_untargeted_facial_scraping" in result.rule_ids
    assert "annex3_employment" in result.rule_ids
    assert result.rule_ids[0] == "art5_untargeted_facial_scraping"


def test_escalate_risk() -> None:
    assert escalate_risk("minimal_risk", "high_risk") == "high_risk"
    assert escalate_risk("prohibited", "high_risk") == "prohibited"


def test_invalid_regex_fails_at_construction() -> None:
    with pytest.raises(ValidationError):
        ClassificationRule(
            id="broken",
            risk_level="high_risk",
            category="test",
            legal_reference="Art. 6",
            patterns=["(unclosed"],
        )
    # A rule bypassing Pydantic validation is still rejected by the classifier constructor.
    broken = ClassificationRule.model_construct(
        id="broken",
        risk_level="high_risk",
        category="test",
        legal_reference="Art. 6",
        description="",
        patterns=["(unclosed"],
        keywords=[],
    )
    with pytest.raises(ConfigError):
        RiskClassifier([broken])
