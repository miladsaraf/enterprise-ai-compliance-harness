"""OpenAI-compatible client pattern for CrewAI or custom agent frameworks.

Agent frameworks usually need two gateway calls:

1. `POST /api/v1/chat/completions` for the model turn (compliance metadata is optional).
2. `POST /api/v1/tools/evaluate` before executing a tool call (ALLOW / BLOCK / REQUIRE_APPROVAL).

Create a key with `ai-harness keys create --tenant default --role client --name agents`
and export `AIH_API_KEY=aih_...`.
"""

import os
from typing import Any

import httpx

BASE_URL = os.environ.get("AIH_BASE_URL", "http://127.0.0.1:8080")
API_KEY = os.environ.get("AIH_API_KEY")


def _headers() -> dict[str, str]:
    headers = {"content-type": "application/json"}
    if API_KEY:
        headers["x-api-key"] = API_KEY
    return headers


def compliant_chat(
    messages: list[dict[str, str]],
    *,
    purpose_id: str = "customer_support",
    locale: str = "en",
    model: str = "gpt-4o-mini",
) -> dict[str, Any]:
    response = httpx.post(
        f"{BASE_URL}/api/v1/chat/completions",
        headers=_headers(),
        json={
            "model": model,
            "messages": messages,
            "metadata": {"purpose_id": purpose_id, "locale": locale},
        },
        timeout=60.0,
    )
    response.raise_for_status()
    return response.json()


def evaluate_tool(tool: str, arguments: dict[str, Any], *, agent_role: str = "support-agent") -> dict[str, Any]:
    response = httpx.post(
        f"{BASE_URL}/api/v1/tools/evaluate",
        headers=_headers(),
        json={"tool": tool, "arguments": arguments, "agent_role": agent_role},
        timeout=30.0,
    )
    response.raise_for_status()
    return response.json()


if __name__ == "__main__":
    result = compliant_chat([{"role": "user", "content": "Summarise ticket 42."}])
    print(result["choices"][0]["message"]["content"])
    print(result["compliance"]["risk_level"])
    decision = evaluate_tool("refund_payment", {"invoice": "42", "amount": "19.00"})
    print(decision["decision"])
