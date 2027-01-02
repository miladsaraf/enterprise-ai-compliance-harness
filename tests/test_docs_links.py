from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
README_FILES = ["README.md", "README.de.md", "README.fr.md", "README.it.md", "README.es.md"]
BENCHMARK_MARKERS = ("0.064", "1.469", "1.653", "6114.87", "671.90", "598.27")


def _markdown_files() -> list[Path]:
    files = [REPO_ROOT / name for name in README_FILES]
    files.extend(sorted((REPO_ROOT / "docs").glob("*.md")))
    return files


def _iter_relative_links(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    links: list[str] = []
    for raw_target in LINK_RE.findall(text):
        target = raw_target.strip()
        if target.startswith("<") and target.endswith(">"):
            target = target[1:-1].strip()
        if not target or target.startswith(("#", "http://", "https://", "mailto:")):
            continue
        target = target.split("#", 1)[0].split("?", 1)[0].strip()
        if target:
            links.append(target)
    return links


def test_no_broken_relative_links_in_readmes_and_docs() -> None:
    broken: list[str] = []
    for path in _markdown_files():
        for target in _iter_relative_links(path):
            resolved = (path.parent / target).resolve()
            if not resolved.exists():
                broken.append(f"{path.relative_to(REPO_ROOT)} -> {target}")
    assert broken == [], "broken relative links:\n" + "\n".join(broken)


def test_language_switcher_links_all_readmes_and_has_no_dead_links() -> None:
    for readme_name in README_FILES:
        path = REPO_ROOT / readme_name
        assert path.is_file(), f"missing {readme_name}"
        text = path.read_text(encoding="utf-8")
        top = "\n".join(text.splitlines()[:2])
        for target in README_FILES:
            assert f"]({target})" in top, f"{readme_name} switcher does not link to {target}"
        normalized = text.replace(",", ".")
        for marker in BENCHMARK_MARKERS:
            assert marker in normalized, f"{readme_name} is missing benchmark value {marker}"
        lowered = text.lower()
        assert (
            "not legal advice" in lowered
            or "keine rechtsberatung" in lowered
            or "pas un conseil juridique" in lowered
            or "non è consulenza legale" in lowered
            or "no es asesoramiento jurídico" in lowered
        )
    # Docs site navigation points at existing docs pages.
    mkdocs_text = (REPO_ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    nav_entries = re.findall(r":\s+([A-Za-z0-9_./-]+\.md)\s*$", mkdocs_text, flags=re.MULTILINE)
    assert nav_entries, "mkdocs.yml nav is empty"
    for entry in nav_entries:
        assert (REPO_ROOT / "docs" / entry).is_file(), f"mkdocs nav points to missing docs/{entry}"


def test_readmes_have_pypi_quickstart_badges_and_entry_points() -> None:
    assert (REPO_ROOT / "docs" / "assets" / "banner.svg").is_file()
    for readme_name in README_FILES:
        text = (REPO_ROOT / readme_name).read_text(encoding="utf-8")
        assert "https://img.shields.io/pypi/v/enterprise-ai-compliance-harness" in text, readme_name
        assert "pip install enterprise-ai-compliance-harness" in text, readme_name
        assert 'pip install "enterprise-ai-compliance-harness[all]"' in text, readme_name
        assert "policies/README.md" in text, readme_name
        assert "examples/" in text, readme_name
    english = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "docs/assets/banner.svg" in english
    for asset in (
        "console-overview-light.png",
        "console-overview-dark.png",
        "console-mobile.png",
        "console-simulator.png",
        "console-approvals.png",
        "console-audit.png",
        "playground-valid.png",
        "playground-tampered.png",
        "cli-demo.svg",
    ):
        assert f"docs/assets/{asset}" in english, f"README.md does not embed docs/assets/{asset}"
    docs_index = (REPO_ROOT / "docs" / "index.md").read_text(encoding="utf-8")
    assert "assets/banner.svg" in docs_index
    assert "assets/console-overview-light.png" in docs_index
    assert "assets/console-mobile.png" in docs_index
    assert "assets/playground-tampered.png" in docs_index
    assert "assets/cli-demo.svg" in docs_index
    assert "assets/architecture.svg" in docs_index


LIVE_DEMO_URL = "https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/"


def test_live_demo_links_and_visual_assets() -> None:
    for readme_name in README_FILES:
        top = "\n".join((REPO_ROOT / readme_name).read_text(encoding="utf-8").splitlines()[:16])
        assert LIVE_DEMO_URL in top, f"{readme_name} does not link the live interactive demo near the top"
    docs_index = (REPO_ROOT / "docs" / "index.md").read_text(encoding="utf-8")
    assert LIVE_DEMO_URL in docs_index
    playground = (REPO_ROOT / "docs" / "playground.md").read_text(encoding="utf-8")
    assert LIVE_DEMO_URL in playground
    assert "assets/playground.html" in playground
    for asset in (
        "console-overview-light.png",
        "console-overview-dark.png",
        "console-mobile.png",
        "console-simulator.png",
        "console-approvals.png",
        "console-audit.png",
        "playground-valid.png",
        "playground-tampered.png",
        "cli-demo.svg",
        "architecture.svg",
        "social-preview.svg",
        "playground.html",
        "playground.css",
        "playground.js",
    ):
        assert (REPO_ROOT / "docs" / "assets" / asset).is_file(), f"missing docs/assets/{asset}"
    assert (REPO_ROOT / "docs" / "openapi.json").is_file()
    assert (REPO_ROOT / "clients" / "typescript" / "client.ts").is_file()
    mkdocs_text = (REPO_ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    assert "Interactive Demo: playground.md" in mkdocs_text
    social = (REPO_ROOT / "docs" / "assets" / "social-preview.svg").read_text(encoding="utf-8")
    assert 'width="1280"' in social and 'height="640"' in social
    assert "v2.0.0" in social
    cli_demo = (REPO_ROOT / "docs" / "assets" / "cli-demo.svg").read_text(encoding="utf-8")
    assert "policy: ok" in cli_demo
    assert "audit verify-checkpoint" in cli_demo
    assert "signature: valid" in cli_demo


def test_citation_version_matches_package_version() -> None:
    from compliance_harness import __version__

    citation = (REPO_ROOT / "CITATION.cff").read_text(encoding="utf-8")
    chart = (REPO_ROOT / "charts" / "enterprise-ai-compliance-harness" / "Chart.yaml").read_text(encoding="utf-8")
    project = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert f"version: {__version__}" in citation
    assert f'version = "{__version__}"' in project
    assert f'appVersion: "{__version__}"' in chart
    assert f"version: {__version__}" in chart
