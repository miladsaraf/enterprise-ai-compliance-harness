from __future__ import annotations

import json
import re
from pathlib import Path

from tests.conftest import Harness

_CONSOLE_DIR = Path(__file__).resolve().parents[1] / "src" / "compliance_harness" / "console"

_REQUIRED_ENDPOINTS = (
    "/api/v1/health",
    "/api/v1/audit/verify",
    "/api/v1/register/purposes",
    "/api/v1/approvals",
    "/api/v1/reports/inventory",
    "/api/v1/reports/audit-export",
    "/api/v1/reports/cbom",
    "/api/v1/reports/ropa",
    "/api/v1/reports/bundle",
    "/api/v1/policy/simulate",
    "/api/v1/auth/me",
    "/metrics",
)


async def test_console_index_is_served(harness: Harness) -> None:
    response = await harness.client.get("/console", follow_redirects=True)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    html = response.text
    assert '<html lang="de"' in html
    assert 'href="/console/styles.css"' in html
    assert 'src="/console/app.js"' in html
    assert 'src="/console/logo-mark.svg"' in html
    assert 'id="approval-filter"' in html
    assert 'id="verify-audit"' in html


async def test_root_redirects_to_console(harness: Harness) -> None:
    response = await harness.client.get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/console/"


async def test_console_static_assets_load(harness: Harness) -> None:
    css = await harness.client.get("/console/styles.css")
    assert css.status_code == 200
    assert "text/css" in css.headers["content-type"]
    assert "--accent" in css.text
    assert 'html[data-theme="dark"]' in css.text

    js = await harness.client.get("/console/app.js")
    assert js.status_code == 200
    assert "javascript" in js.headers["content-type"]
    assert '"use strict"' in js.text

    logo = await harness.client.get("/console/logo-mark.svg")
    assert logo.status_code == 200
    assert "image/svg+xml" in logo.headers["content-type"]
    assert "linearGradient" in logo.text


async def test_console_uses_only_real_endpoints(harness: Harness) -> None:
    js = (_CONSOLE_DIR / "app.js").read_text(encoding="utf-8")
    html = (_CONSOLE_DIR / "index.html").read_text(encoding="utf-8")
    paths = set(harness.app.openapi()["paths"])

    for endpoint in _REQUIRED_ENDPOINTS:
        assert endpoint in js or endpoint in html, f"console does not call {endpoint}"
    assert "/api/v1/approvals/" in js
    for template in (
        "/api/v1/approvals/{ticket_id}",
        "/api/v1/approvals/{ticket_id}/approve",
        "/api/v1/approvals/{ticket_id}/reject",
    ):
        assert template in paths

    # No external assets, no mock data, no credentials.
    for asset in ("index.html", "styles.css", "app.js"):
        text = (_CONSOLE_DIR / asset).read_text(encoding="utf-8")
        assert not re.search(r"https?://", text), f"external URL in {asset}"
        assert "localhost" not in text
        assert "TODO" not in text
        assert "mock" not in text.lower()
        assert "api_key" not in text.lower()


def test_console_covers_all_five_languages() -> None:
    js = (_CONSOLE_DIR / "app.js").read_text(encoding="utf-8")
    locales = ("de", "en", "fr", "it", "es")
    for locale in locales:
        assert re.search(rf"^\s{{2}}{locale}:\s*\{{", js, re.MULTILINE), f"missing locale {locale}"
    for key in (
        "nav.approvals",
        "approvals.approve",
        "approvals.reject",
        "badge.valid",
        "reports.cbom",
        "overview.scorecardTitle",
        "overview.quickRopa",
    ):
        assert js.count(f'"{key}"') >= 5, f"translation key {key} missing in a locale"

    html = (_CONSOLE_DIR / "index.html").read_text(encoding="utf-8")
    for locale in locales:
        assert f'data-locale="{locale}"' in html
    for key in ("nav.overview", "nav.purposes", "nav.simulator", "nav.approvals", "nav.reports"):
        assert f'data-i18n="{key}"' in html


def test_console_v1_features_are_present() -> None:
    html = (_CONSOLE_DIR / "index.html").read_text(encoding="utf-8")
    js = (_CONSOLE_DIR / "app.js").read_text(encoding="utf-8")
    for element_id in (
        "signin-modal",
        "api-key-input",
        "signin-form",
        "auth-zone",
        "sim-form",
        "sim-sample",
        "sim-prompt",
        "sim-purpose",
        "approval-risk-filter",
        "ticket-drawer",
        "drawer-close",
        "metrics-refresh",
        "metrics-snapshot",
        "download-bundle",
    ):
        assert f'id="{element_id}"' in html, f"missing element {element_id}"
    assert "x-api-key" in js
    assert "sessionStorage" in js
    assert "fetch(\"/metrics\"" in js
    assert "/api/v1/reports/bundle" in js
    assert "/api/v1/policy/simulate" in js
    assert "/api/v1/auth/me" in js
    assert "SIM_SAMPLES" in js
    for scenario in ("prohibited", "recruitment", "credit", "support", "synthetic"):
        assert f"data-i18n=\"simulator.sample{scenario.capitalize()}\"" in html


def test_console_v1_3_executive_scorecard() -> None:
    html = (_CONSOLE_DIR / "index.html").read_text(encoding="utf-8")
    js = (_CONSOLE_DIR / "app.js").read_text(encoding="utf-8")
    for element_id in (
        "kpi-grid",
        "chart-risk",
        "chart-hitl",
        "chart-rag",
        "adapter-matrix",
        "quick-sample",
        "quick-verify",
        "quick-bundle",
    ):
        assert f'id="{element_id}"' in html, f"missing element {element_id}"
    assert 'data-download="/api/v1/reports/ropa"' in html
    assert 'data-download="/api/v1/audit/checkpoint"' in html
    for endpoint in ("/api/v1/health", "/api/v1/audit/verify", "/api/v1/approvals", "/metrics", "/api/v1/reports/inventory"):
        assert endpoint in js, f"scorecard does not use {endpoint}"
    assert "barChartSvg" in js
    assert "donutChartSvg" in js
    assert "parseMetricSamples" in js
    assert "quickRunSample" in js
    assert "URLSearchParams" in js
    css = (_CONSOLE_DIR / "styles.css").read_text(encoding="utf-8")
    assert ".kpi-grid" in css
    assert ".chart-svg" in css
    assert ".adapter-matrix" in css


def test_console_i18n_keys_match_across_locales() -> None:
    js = (_CONSOLE_DIR / "app.js").read_text(encoding="utf-8")
    locales = ("de", "en", "fr", "it", "es")
    match = re.search(
        r"const I18N = \{\n  de: \{(.*?)\n  \},\n  en: \{(.*?)\n  \},\n  fr: \{(.*?)\n  \},\n  it: \{(.*?)\n  \},\n  es: \{(.*?)\n  \}\n\};",
        js,
        re.DOTALL,
    )
    assert match is not None, "I18N block not found"
    locale_blocks = dict(zip(locales, match.groups(), strict=True))
    key_sets: dict[str, set[str]] = {}
    for locale, block in locale_blocks.items():
        entries = re.findall(r'^\s{4}"([^"]+)":\s*"([^"]*)"', block, re.MULTILINE)
        keys = [key for key, _ in entries]
        assert keys, f"no keys found for {locale}"
        assert len(keys) == len(set(keys)), f"duplicate keys in {locale}"
        values = dict(entries)
        assert len(values) == len(keys), f"multiline or malformed value in {locale}"
        for key, value in values.items():
            assert value.strip(), f"empty translation for {locale}:{key}"
            assert value != key, f"untranslated placeholder for {locale}:{key}"
        key_sets[locale] = set(keys)
    assert all(key_sets[locale] == key_sets["en"] for locale in locales), "locale key mismatch"
    # Italian and Spanish must be real translations, not copied English fallbacks.
    for locale in ("it", "es"):
        catalog = json.loads("{" + locale_blocks[locale] + "}")
        english = json.loads("{" + locale_blocks["en"] + "}")
        allowed_identical = {
            "auth.keyPlaceholder",
            "auth.tenant",
            "purposes.id",
            "purposes.dpia",
            "simulator.no",
            "approvals.ticket",
            "reports.inventoryJson",
            "reports.inventoryMd",
            "reports.auditExportJson",
            "reports.auditExportMd",
            "reports.cbom",
            "overview.verdictFailedOpen",
        }
        shared = [
            key
            for key, value in catalog.items()
            if value == english[key] and key not in allowed_identical
        ]
        assert not shared, f"{locale} has untranslated English values: {shared[:10]}"

    html = (_CONSOLE_DIR / "index.html").read_text(encoding="utf-8")
    html_keys = set(re.findall(r'data-i18n="([^"]+)"', html)) | set(
        re.findall(r'data-i18n-aria-label="([^"]+)"', html)
    ) | set(re.findall(r'data-i18n-placeholder="([^"]+)"', html))
    for locale, keys in key_sets.items():
        missing = sorted(html_keys - keys)
        assert not missing, f"keys used in index.html missing from {locale}: {missing}"

    # Every key referenced through t("...") in app.js must exist in all locales.
    referenced = set(re.findall(r'\bt\("([a-z][A-Za-z0-9_.]+)"', js))
    ui_keys = set(re.findall(r'\bt\(`([a-z][A-Za-z0-9_.]+)\.\$\{', js))
    for key in sorted(referenced):
        for locale in locales:
            assert key in key_sets[locale], f"key {key} used in app.js missing from {locale}"
    for prefix in ui_keys:
        if prefix == "risk":
            for level in ("prohibited", "high_risk", "limited_risk", "minimal_risk"):
                assert f"risk.{level}" in key_sets["en"]
        elif prefix == "approvals":
            for status in ("pending", "approved", "rejected"):
                assert f"approvals.{status}" in key_sets["en"]
