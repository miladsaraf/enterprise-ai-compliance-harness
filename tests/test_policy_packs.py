from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from compliance_harness.cli import app as cli_app
from compliance_harness.services.policy_bundle import PolicyBundle, load_policy_file

REPO_ROOT = Path(__file__).resolve().parents[1]
PACK_DIR = REPO_ROOT / "policies"
EXPECTED_PACKS = {
    "banking-eu.yaml",
    "hr-recruitment-eu.yaml",
    "healthcare-eu.yaml",
    "saas-support-eu.yaml",
    "minimal-gdpr.yaml",
}
PACK_FILES = sorted(PACK_DIR.glob("*.yaml"))
runner = CliRunner()


def test_expected_policy_packs_exist() -> None:
    assert {path.name for path in PACK_FILES} == EXPECTED_PACKS
    assert (PACK_DIR / "README.md").is_file()


@pytest.mark.parametrize("path", PACK_FILES, ids=[path.name for path in PACK_FILES])
def test_policy_pack_validates_via_cli_and_schema(path: Path) -> None:
    result = runner.invoke(cli_app, ["policy", "validate", str(path)])
    assert result.exit_code == 0, result.output
    assert "policy: ok" in result.output

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    bundle = PolicyBundle.model_validate(data)
    assert bundle.kind == "PolicyBundle"
    policy = load_policy_file(path)
    assert policy.policy_version == bundle.metadata.version
    assert policy.rules, f"{path.name} has no rules"
    assert policy.purposes, f"{path.name} has no purposes"
    assert len(policy.policy_hash) == 64


def test_policy_packs_cover_industry_focus() -> None:
    banking = load_policy_file(PACK_DIR / "banking-eu.yaml")
    assert {"annex3_credit", "annex3_fraud_aml", "art5_social_scoring"} <= {rule.id for rule in banking.rules}
    assert "credit_decision_support" in {purpose.id for purpose in banking.purposes}

    hr = load_policy_file(PACK_DIR / "hr-recruitment-eu.yaml")
    assert {"annex3_employment", "art5_emotion_workplace_education"} <= {rule.id for rule in hr.rules}
    assert hr.adapters.hitl.enabled and "high_risk" in hr.adapters.hitl.approval_required_risks

    healthcare = load_policy_file(PACK_DIR / "healthcare-eu.yaml")
    assert "annex3_health" in {rule.id for rule in healthcare.rules}
    assert healthcare.adapters.rag.min_score >= 0.85
    assert healthcare.adapters.pii.region == "EU"

    support = load_policy_file(PACK_DIR / "saas-support-eu.yaml")
    assert "art50_synthetic_content" in {rule.id for rule in support.rules}
    assert "customer_support" in {purpose.id for purpose in support.purposes}

    minimal = load_policy_file(PACK_DIR / "minimal-gdpr.yaml")
    assert minimal.audit.enabled and minimal.audit.store_content is False
    assert minimal.adapters.hitl.approval_required_risks == []
