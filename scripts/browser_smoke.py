"""Playwright browser smoke test for the console (ai-harness demo) and static playground.

Starts `ai-harness demo` on a local port, serves docs/ on another local port and drives Chromium
through the main console surfaces and the zero-server interactive demo. Exits non-zero on failure.
"""

from __future__ import annotations

import functools
import http.server
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
CONSOLE_PORT = int(os.environ.get("AIH_SMOKE_CONSOLE_PORT", "8099"))
STATIC_PORT = int(os.environ.get("AIH_SMOKE_STATIC_PORT", "8098"))


def _free(port: int) -> None:
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", port))


def _wait_for(url: str, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    last_error: Exception | None = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status < 500:
                    return
        except Exception as exc:  # noqa: BLE001 - keep polling until timeout
            last_error = exc
        time.sleep(0.3)
    raise RuntimeError(f"server at {url} did not become ready: {last_error}")


class _Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return


def _start_static_server(directory: Path, port: int) -> http.server.ThreadingHTTPServer:
    handler = functools.partial(_Handler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def _check_console(page: Page) -> None:
    base = f"http://127.0.0.1:{CONSOLE_PORT}/console/"
    page.goto(f"{base}?lang=en&theme=light", wait_until="networkidle")
    expect(page.locator("html")).to_have_attribute("lang", "en")
    expect(page.locator("#kpi-grid .kpi")).to_have_count(6)
    expect(page.locator("#audit-badge")).to_contain_text("Audit chain valid")
    expect(page.locator("#chart-risk svg")).to_be_visible()
    expect(page.locator("#chart-hitl svg")).to_be_visible()
    expect(page.locator("#adapter-matrix .adapter-card")).to_have_count(5)

    # Language switch across all five locales.
    for locale, marker in (
        ("de", "Executive-Übersicht"),
        ("fr", "Tableau de bord exécutif"),
        ("it", "Pannello esecutivo"),
        ("es", "Panel ejecutivo"),
        ("en", "Executive Scorecard"),
    ):
        page.click(f'button[data-locale="{locale}"]')
        expect(page.locator("html")).to_have_attribute("lang", locale)
        expect(page.locator('button[data-tab="overview"]')).to_contain_text(marker)

    # Theme switch.
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    page.click("#theme-toggle")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.click("#theme-toggle")
    expect(page.locator("html")).to_have_attribute("data-theme", "light")

    # Policy simulator: load sample and run.
    page.click('button[data-tab="simulator"]')
    expect(page.locator('[data-panel="simulator"]')).to_be_visible()
    page.select_option("#sim-sample", "credit")
    page.click("#sim-run")
    expect(page.locator("#sim-result")).to_be_visible()
    expect(page.locator("#sim-result")).to_contain_text("annex3_credit")

    # Approvals: list loads and a ticket drawer opens.
    page.click('button[data-tab="approvals"]')
    expect(page.locator('[data-panel="approvals"]')).to_be_visible()
    expect(page.locator("#approval-list .ticket").first).to_be_visible()
    page.locator("#approval-list button[data-open-ticket]").first.click()
    expect(page.locator("#ticket-drawer")).to_be_visible()
    expect(page.locator("#ticket-drawer-body")).to_contain_text("Tenant")
    page.click("#drawer-close")
    expect(page.locator("#ticket-drawer")).to_be_hidden()

    # Audit & evidence: verify chain and checkpoint export button.
    page.click('button[data-tab="reports"]')
    page.click("#verify-audit")
    expect(page.locator("#verify-result")).to_contain_text("Valid")
    expect(page.locator('button[data-download="/api/v1/audit/checkpoint"]')).to_be_visible()

    # Mobile viewport still renders the scorecard.
    page.set_viewport_size({"width": 390, "height": 844})
    page.click('button[data-tab="overview"]')
    expect(page.locator("#kpi-grid .kpi")).to_have_count(6)
    expect(page.locator("#audit-badge")).to_be_visible()


def _check_playground(page: Page) -> None:
    url = f"http://127.0.0.1:{STATIC_PORT}/assets/playground.html"
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(f"{url}?lang=en&theme=light&scenario=support", wait_until="networkidle")
    expect(page.locator("#chain-pill")).to_contain_text("Chain valid")
    expect(page.locator("#result-pill")).to_contain_text("Allowed")
    expect(page.locator("#result-body")).to_contain_text("anna.schmidt@example.com")
    expect(page.locator("#result-body")).to_contain_text("<EMAIL_1>")
    expect(page.locator("#audit-body tr")).to_have_count(1)

    # Tamper entry #1: the chain must be reported invalid at sequence 1.
    page.click("#tamper-chain")
    expect(page.locator("#chain-pill")).to_contain_text("Chain invalid at sequence 1")
    expect(page.locator("#chain-pill")).to_contain_text("event hash mismatch")
    expect(page.locator("tr.tampered")).to_have_count(1)

    # Verify keeps it invalid, then reset returns to a valid empty chain.
    page.click("#verify-chain")
    expect(page.locator("#chain-pill")).to_contain_text("Chain invalid at sequence 1")
    page.click("#reset-chain")
    expect(page.locator("#chain-pill")).to_contain_text("Chain valid")
    expect(page.locator("#audit-body tr")).to_have_count(0)

    # Run a prohibited scenario: blocked with an Art. 5 verdict and a fresh valid event.
    page.click('button[data-scenario="prohibited"]')
    page.click("#run")
    expect(page.locator("#result-pill")).to_contain_text("Blocked")
    expect(page.locator("#chain-pill")).to_contain_text("Chain valid")
    expect(page.locator("#audit-body tr")).to_have_count(1)
    expect(page.locator("#chain-message")).to_be_hidden()

    # Language switch.
    page.click('button[data-locale="de"]')
    expect(page.locator("html")).to_have_attribute("lang", "de")
    expect(page.locator("#run")).to_contain_text("Compliance-Prüfung starten")


def main() -> int:
    for port in (CONSOLE_PORT, STATIC_PORT):
        _free(port)
    ai_harness = Path(sys.executable).parent / "ai-harness"
    command = [str(ai_harness), "demo", "--port", str(CONSOLE_PORT)]
    if not ai_harness.is_file():
        command = [sys.executable, "-m", "compliance_harness.cli", "demo", "--port", str(CONSOLE_PORT)]
    env = {**os.environ, "AIH_LOG_LEVEL": "WARNING"}
    server = subprocess.Popen(
        command,
        cwd=REPO_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    static_server = _start_static_server(REPO_ROOT / "docs", STATIC_PORT)
    try:
        _wait_for(f"http://127.0.0.1:{CONSOLE_PORT}/api/v1/health")
        launch_args: dict[str, object] = {"headless": True}
        channel = os.environ.get("AIH_SMOKE_BROWSER_CHANNEL")
        if channel:
            launch_args["channel"] = channel
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(**launch_args)  # type: ignore[arg-type]
            try:
                context = browser.new_context(viewport={"width": 1440, "height": 1000})
                page = context.new_page()
                console_errors: list[str] = []
                page.on("pageerror", lambda error: console_errors.append(str(error)))
                _check_console(page)
                _check_playground(page)
                assert not console_errors, f"browser page errors: {console_errors}"
            finally:
                browser.close()
        print("browser smoke: ok")
        return 0
    finally:
        static_server.shutdown()
        static_server.server_close()
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
        output = server.stdout.read() if server.stdout is not None else ""
        if "Traceback" in output:
            print(output)


if __name__ == "__main__":
    raise SystemExit(main())
