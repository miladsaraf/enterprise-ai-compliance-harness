from __future__ import annotations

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


def test_console_covers_all_three_languages() -> None:
    js = (_CONSOLE_DIR / "app.js").read_text(encoding="utf-8")
    assert re.search(r"^\s{2}de:\s*\{", js, re.MULTILINE)
    assert re.search(r"^\s{2}en:\s*\{", js, re.MULTILINE)
    assert re.search(r"^\s{2}fr:\s*\{", js, re.MULTILINE)
    for key in ("nav.approvals", "approvals.approve", "approvals.reject", "badge.valid", "reports.cbom"):
        assert js.count(f'"{key}"') >= 3, f"translation key {key} missing in a locale"

    html = (_CONSOLE_DIR / "index.html").read_text(encoding="utf-8")
    for locale in ("de", "en", "fr"):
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


def test_console_i18n_keys_match_across_locales() -> None:
    js = (_CONSOLE_DIR / "app.js").read_text(encoding="utf-8")
    match = re.search(
        r"const I18N = \{\n  de: \{(.*?)\n  \},\n  en: \{(.*?)\n  \},\n  fr: \{(.*?)\n  \}\n\};",
        js,
        re.DOTALL,
    )
    assert match is not None, "I18N block not found"
    locale_blocks = dict(zip(("de", "en", "fr"), match.groups(), strict=True))
    key_sets: dict[str, set[str]] = {}
    for locale, block in locale_blocks.items():
        keys = re.findall(r'^\s{4}"([^"]+)":', block, re.MULTILINE)
        assert keys, f"no keys found for {locale}"
        assert len(keys) == len(set(keys)), f"duplicate keys in {locale}"
        key_sets[locale] = set(keys)
    assert key_sets["de"] == key_sets["en"] == key_sets["fr"]

    html = (_CONSOLE_DIR / "index.html").read_text(encoding="utf-8")
    html_keys = set(re.findall(r'data-i18n="([^"]+)"', html)) | set(
        re.findall(r'data-i18n-aria-label="([^"]+)"', html)
    ) | set(re.findall(r'data-i18n-placeholder="([^"]+)"', html))
    for locale, keys in key_sets.items():
        missing = sorted(html_keys - keys)
        assert not missing, f"keys used in index.html missing from {locale}: {missing}"
