from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SPACE_APP = REPO_ROOT / "hf_space" / "app.py"


def _load_space_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("aih_hf_space_app", SPACE_APP)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def space() -> ModuleType:
    return _load_space_module()


def test_all_sample_scenarios_classify_deterministically(space: ModuleType) -> None:
    choices = space.sample_choices()
    assert len(choices) == 5
    expected = {
        "prohibited_social_scoring": ("prohibited", True, False),
        "high_risk_recruitment": ("high_risk", False, True),
        "high_risk_credit": ("high_risk", False, True),
        "customer_chatbot": ("limited_risk", False, False),
        "synthetic_content": ("limited_risk", False, False),
    }
    for _label, scenario_id in choices:
        prompt, purpose_id, risk_tier, tool = space.scenario_values(scenario_id)
        result = space.run_classifier_demo(prompt, purpose_id, risk_tier, tool)
        assert "error" not in result, result
        risk, blocked, approval = expected[scenario_id]
        assert result["risk_level"] == risk
        assert result["blocked"] is blocked
        assert result["approval_required"] is approval
        assert result["transparency_notice"]
        assert result["policy_hash"]
    prohibited = space.classify_prompt(space.scenario_values("prohibited_social_scoring")[0])
    assert "art5_social_scoring" in prohibited["rule_ids"]
    assert "Art. 5" in " ".join(prohibited["legal_references"])
    synthetic = space.classify_prompt(space.scenario_values("synthetic_content")[0])
    assert synthetic["synthetic_notice"] is True
    assert "synthetic" in synthetic["transparency_notice"].lower()


def test_tool_governance_and_validation(space: ModuleType) -> None:
    blocked = space.classify_prompt("Clean up old records", tool="delete_customer_records")
    assert blocked["tool_decision"] == "BLOCK"
    assert blocked["blocked"] is True
    assert blocked["tool_rule_id"] == "tool_destructive_operation"

    approval = space.classify_prompt("Run diagnostics", tool="shell_exec")
    assert approval["tool_decision"] == "REQUIRE_APPROVAL"
    assert approval["approval_required"] is True

    error = space.run_classifier_demo("", "", "", "")
    assert "error" in error
    with pytest.raises(ValueError, match="unknown purpose"):
        space.classify_prompt("hello", purpose_id="not_a_purpose")
    with pytest.raises(ValueError, match="unknown scenario"):
        space.scenario_values("nope")


def test_pii_redaction_preview_uses_real_adapter(space: ModuleType) -> None:
    result = space.redact_preview(
        "Contact max.mustermann@example.com, IBAN DE89370400440532013000 about invoice 42."
    )
    assert result["available"] is True, result["status"]
    assert result["placeholder_count"] >= 1
    assert "max.mustermann@example.com" not in result["redacted"]
    assert "DE89370400440532013000" not in result["redacted"]
    assert result["placeholders"]
    assert "<" in result["redacted"]

    empty = space.redact_preview("   ")
    assert empty["available"] is False
    assert "Enter text" in empty["status"]


def test_policy_summary_matches_bundled_policy(space: ModuleType) -> None:
    summary = space.policy_summary()
    assert len(summary["policy_hash"]) == 64
    assert summary["policy_version"]
    assert summary["rule_count"] > 0
    assert summary["purpose_count"] > 0
    assert {adapter["name"] for adapter in summary["adapters"]} == {"pii", "rag", "hitl", "pqc", "edge"}


def test_simulation_reports_no_model_call_and_no_state_change(space: ModuleType) -> None:
    result = space.simulate_policy("Rank these candidates for our hiring decision: Alice, Bob.", "recruitment_screening")
    assert result["risk_level"] == "high_risk"
    assert result["approval_required"] is True
    assert result["model_called"] is False
    assert result["audit_state_changed"] is False
    assert len(result["prompt_sha256"]) == 64


def test_audit_chain_verifies_and_detects_tampering(space: ModuleType) -> None:
    chain: list[dict[str, Any]] = space.build_chain()
    verification = space.verify_chain(chain)
    assert verification["valid"] is True
    assert verification["event_count"] == 3
    assert verification["head_hash"] == chain[-1]["event_hash"]
    assert "Chain valid" in space.describe_chain(chain, verification)

    tampered = space.tamper_chain(chain, 2)
    tampered_result = space.verify_chain(tampered)
    assert tampered_result["valid"] is False
    assert tampered_result["broken_at_seq"] == 2
    assert tampered_result["detail"] == "event hash mismatch"
    assert space.verify_chain(chain)["valid"] is True
    assert "Tampering detected" in space.describe_chain(tampered, tampered_result)

    state, output, markdown = space.ui_tamper(chain)
    assert state is output
    assert "Tampering detected" in markdown
    reset_state, reset_output, reset_markdown = space.ui_reset()
    assert reset_state is reset_output
    assert "Chain valid" in reset_markdown
    verified_state, verified_markdown = space.ui_verify(chain)
    assert verified_state is chain
    assert "Chain valid" in verified_markdown

    prompt, purpose, risk, tool = space.ui_load_scenario("high_risk_credit")
    assert "credit score" in prompt
    assert purpose == "credit_decision_support"
    assert risk == "" and tool == ""
