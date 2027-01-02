from __future__ import annotations

import json
from pathlib import Path

from compliance_harness import __version__
from compliance_harness.config import PolicyConfig
from compliance_harness.main import create_app

REPO_ROOT = Path(__file__).resolve().parents[1]
OPENAPI_FILE = REPO_ROOT / "docs" / "openapi.json"


def _live_schema() -> dict[str, object]:
    app = create_app(PolicyConfig.load(REPO_ROOT / "config.yaml"))
    return app.openapi()


def test_openapi_export_matches_live_app() -> None:
    assert OPENAPI_FILE.is_file(), "docs/openapi.json is missing"
    exported = json.loads(OPENAPI_FILE.read_text(encoding="utf-8"))
    live = _live_schema()
    assert exported == live, "docs/openapi.json drifted from the FastAPI app; regenerate it"


def test_openapi_export_metadata_and_paths() -> None:
    exported = json.loads(OPENAPI_FILE.read_text(encoding="utf-8"))
    assert exported["info"]["version"] == __version__
    assert exported["info"]["title"] == "Enterprise AI Compliance Harness"
    paths = exported["paths"]
    for path in (
        "/api/v1/chat/completions",
        "/api/v1/policy/simulate",
        "/api/v1/approvals",
        "/api/v1/approvals/{ticket_id}",
        "/api/v1/approvals/{ticket_id}/approve",
        "/api/v1/approvals/{ticket_id}/reject",
        "/api/v1/audit/verify",
        "/api/v1/audit/checkpoint",
        "/api/v1/webhooks/deliveries",
        "/api/v1/reports/inventory",
        "/api/v1/reports/ropa",
        "/api/v1/reports/bundle",
        "/metrics",
    ):
        assert path in paths, f"openapi export is missing {path}"


def test_docs_do_not_let_openapi_json_drift() -> None:
    exported = json.loads(OPENAPI_FILE.read_text(encoding="utf-8"))
    assert exported["info"]["version"] == __version__
