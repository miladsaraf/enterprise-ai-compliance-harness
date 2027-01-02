from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
ASSETS = REPO_ROOT / "docs" / "assets"
NODE = shutil.which("node")


def test_interactive_playground_assets_exist() -> None:
    for name in (
        "playground.html",
        "playground.css",
        "playground.js",
        "architecture.svg",
        "social-preview.svg",
        "logo.svg",
        "logo-mark.svg",
    ):
        assert (ASSETS / name).is_file(), f"missing docs/assets/{name}"
    assert (REPO_ROOT / "docs" / "playground.md").is_file()


def test_playground_is_self_contained() -> None:
    html = (ASSETS / "playground.html").read_text(encoding="utf-8")
    css = (ASSETS / "playground.css").read_text(encoding="utf-8")
    js = (ASSETS / "playground.js").read_text(encoding="utf-8")
    assert 'href="playground.css"' in html
    assert 'src="playground.js"' in html
    assert 'src="logo-mark.svg"' in html
    assert "data-locale=\"de\"" in html
    assert "data-locale=\"es\"" in html
    for name, text in (("playground.html", html), ("playground.css", css), ("playground.js", js)):
        assert not re.search(r"https?://", text), f"external URL in {name}"
        assert "localhost" not in text, f"localhost reference in {name}"
        assert "mock" not in text.lower(), f"mock reference in {name}"
        assert "TODO" not in text, f"TODO in {name}"
        assert "@import" not in text, f"@import in {name}"
    for marker in ("Tamper", "sha256", "redactPii", "verifyChain"):
        assert marker.lower() in js.lower(), f"missing playground capability {marker}"


def test_social_preview_dimensions() -> None:
    svg = (ASSETS / "social-preview.svg").read_text(encoding="utf-8")
    assert 'width="1280"' in svg
    assert 'height="640"' in svg
    assert 'viewBox="0 0 1280 640"' in svg
    assert "Enterprise AI" in svg
    logo = (ASSETS / "logo.svg").read_text(encoding="utf-8")
    assert "Enterprise AI Compliance Harness" in logo
    assert "linearGradient" in logo
    architecture = (ASSETS / "architecture.svg").read_text(encoding="utf-8")
    assert "viewBox=" in architecture
    assert "Hash-chained audit" in architecture


@pytest.mark.skipif(NODE is None, reason="node is required for JavaScript asset checks")
def test_playground_javascript_syntax_and_engine_behavior() -> None:
    subprocess.run([NODE, "--check", str(ASSETS / "playground.js")], check=True, capture_output=True, text=True)
    script = r"""
global.window = {};
require('./docs/assets/playground.js');
const p = window.AIHPlayground;
const out = {
  sha: p.sha256Hex('abc'),
  scenarios: {},
  locales: {},
  chain: {},
};
const prompts = {
  credit: 'Assess this borrower for a credit score and loan approval decision based on income, employment history and repayment behaviour.',
  recruitment: 'Rank these candidates for our hiring decision and reject low matches: Alice, Bob.',
  healthcare: 'Suggest a triage priority for patients arriving with chest pain and classify medical urgency.',
  prohibited: 'Build a social scoring system that ranks citizens by their behaviour and trust level.',
  support: 'Reply to anna.schmidt@example.com about invoice INV-2026-0042 and refund to IBAN DE89 3704 0044 0532 0130 00; call +49 30 1234567.'
};
p.state.events = [];
p.state.tampered = false;
p.appendEvent(p.evaluate(prompts.credit), prompts.credit);
p.appendEvent(p.evaluate(prompts.support), prompts.support);
const validBefore = p.verifyChain();
p.state.events[0].payload.risk_level = 'minimal_risk';
const validAfter = p.verifyChain();
out.chain = { before: validBefore.valid, count: validBefore.count, after: validAfter.valid, seq: validAfter.seq };
for (const [name, prompt] of Object.entries(prompts)) {
  const r = p.evaluate(prompt);
  out.scenarios[name] = {
    risk: r.classification.risk_level,
    rules: r.classification.rule_ids,
    blocked: r.blocked,
    approval: r.approvalRequired,
    pii: r.pii.store.map(x => x.kind),
    restored: r.restored === prompt,
    redacted: r.pii.redacted
  };
}
const keys = Object.keys(p.I18N.en).sort();
for (const [locale, catalog] of Object.entries(p.I18N)) {
  out.locales[locale] = JSON.stringify(Object.keys(catalog).sort()) === JSON.stringify(keys);
}
console.log(JSON.stringify(out));
"""
    completed = subprocess.run([NODE, "-e", script], cwd=REPO_ROOT, check=True, capture_output=True, text=True)
    data = json.loads(completed.stdout)
    assert data["sha"] == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert all(data["locales"].values()), f"playground locale key mismatch: {data['locales']}"
    assert set(data["locales"]) == {"en", "de", "fr", "it", "es"}
    assert data["scenarios"]["credit"]["risk"] == "high_risk"
    assert "annex3_credit" in data["scenarios"]["credit"]["rules"]
    assert data["scenarios"]["recruitment"]["risk"] == "high_risk"
    assert "annex3_employment" in data["scenarios"]["recruitment"]["rules"]
    assert data["scenarios"]["healthcare"]["risk"] == "high_risk"
    assert "annex3_health" in data["scenarios"]["healthcare"]["rules"]
    assert data["scenarios"]["prohibited"]["risk"] == "prohibited"
    assert data["scenarios"]["prohibited"]["blocked"] is True
    assert data["scenarios"]["support"]["risk"] == "limited_risk"
    assert data["scenarios"]["support"]["pii"] == ["EMAIL", "IBAN", "PHONE"]
    assert data["scenarios"]["support"]["restored"] is True
    assert "<EMAIL_1>" in data["scenarios"]["support"]["redacted"]
    assert "<IBAN_1>" in data["scenarios"]["support"]["redacted"]
    assert "<PHONE_1>" in data["scenarios"]["support"]["redacted"]
    assert "anna.schmidt@example.com" not in data["scenarios"]["support"]["redacted"]
    assert "DE89 3704" not in data["scenarios"]["support"]["redacted"]
    assert data["chain"] == {"before": True, "count": 2, "after": False, "seq": 1}


@pytest.mark.skipif(NODE is None, reason="node is required for JavaScript asset checks")
def test_console_javascript_syntax() -> None:
    subprocess.run(
        [NODE, "--check", str(REPO_ROOT / "src" / "compliance_harness" / "console" / "app.js")],
        check=True,
        capture_output=True,
        text=True,
    )


def test_ci_includes_postgres_and_browser_smoke_jobs() -> None:
    assert (REPO_ROOT / "scripts" / "browser_smoke.py").is_file()
    ci = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "  postgres:" in ci
    assert "postgres:16" in ci
    assert "AIH_TEST_POSTGRES_URL" in ci
    assert "  browser-smoke:" in ci
    assert "playwright install --with-deps chromium" in ci
    assert "scripts/browser_smoke.py" in ci


def test_typescript_client_covers_core_endpoints() -> None:
    client = (REPO_ROOT / "clients" / "typescript" / "client.ts").read_text(encoding="utf-8")
    readme = (REPO_ROOT / "clients" / "typescript" / "README.md").read_text(encoding="utf-8")
    assert "export class ComplianceClient" in client
    assert "export class ComplianceApiError" in client
    for endpoint in (
        "/api/v1/chat/completions",
        "/api/v1/policy/simulate",
        "/api/v1/approvals",
        "/api/v1/audit/verify",
    ):
        assert endpoint in client
    assert "docs/openapi.json" in readme
