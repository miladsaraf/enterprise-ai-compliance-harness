from __future__ import annotations

import ast
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = REPO_ROOT / "examples"
PYTHON_EXAMPLES = ("openai_sdk.py", "langchain_example.py", "crewai_or_agents.py")


def test_examples_exist() -> None:
    for name in (*PYTHON_EXAMPLES, "litellm_config.yaml"):
        assert (EXAMPLES / name).is_file(), f"missing examples/{name}"


def test_python_examples_have_valid_syntax() -> None:
    for name in PYTHON_EXAMPLES:
        source = (EXAMPLES / name).read_text(encoding="utf-8")
        ast.parse(source, filename=name)
        assert "/api/v1" in source or "compliance" in source


def test_litellm_config_points_at_compliance_gateway() -> None:
    config = yaml.safe_load((EXAMPLES / "litellm_config.yaml").read_text(encoding="utf-8"))
    assert config.get("model_list")
    params = config["model_list"][0]["litellm_params"]
    assert params["api_base"].endswith("/api/v1")
    assert params["api_key"] == "os.environ/AIH_API_KEY"


def test_agent_example_calls_policy_endpoints() -> None:
    source = (EXAMPLES / "crewai_or_agents.py").read_text(encoding="utf-8")
    assert "/api/v1/chat/completions" in source
    assert "/api/v1/tools/evaluate" in source
