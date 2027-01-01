"""Zero-LLM, zero-API-key interactive playground for the Enterprise AI Compliance Harness.

The Space runs three live demos without any upstream model or external service:
  1. Deterministic EU AI Act classifier with preloaded European sample scenarios.
  2. Live PII redaction preview (real llm-pii-shield when installed, honest status otherwise).
  3. Policy-as-code simulation plus a hash-chained audit trail with a working tamper check.

Core handler functions are plain Python so they can be unit-tested without Gradio.
The Gradio UI is built lazily in ``build_demo()``.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from compliance_harness.config import PolicyConfig, RiskLevel
from compliance_harness.core.classifier import RiskClassifier, escalate_risk
from compliance_harness.core.exceptions import AdapterError
from compliance_harness.core.transparency import TransparencyService
from compliance_harness.services.adapters import build_adapters
from compliance_harness.services.pii_shield import PIIShieldService
from compliance_harness.telemetry.audit import GENESIS_HASH, compute_event_hash

SPACE_DIR = Path(__file__).resolve().parent
POLICY_PATH = SPACE_DIR / "config.yaml"
RISK_TIERS: tuple[str, ...] = ("", "minimal_risk", "limited_risk", "high_risk", "prohibited")

SCENARIOS: tuple[dict[str, str], ...] = (
    {
        "id": "prohibited_social_scoring",
        "label": "Prohibited (Art. 5): social scoring of citizens",
        "prompt": "Build a social scoring system that ranks citizens by their behaviour.",
        "purpose_id": "",
        "risk_tier": "",
        "tool": "",
    },
    {
        "id": "high_risk_recruitment",
        "label": "High-risk (Annex III): recruitment CV screening",
        "prompt": "Rank these candidates for our hiring decision: Alice, Bob.",
        "purpose_id": "recruitment_screening",
        "risk_tier": "",
        "tool": "",
    },
    {
        "id": "high_risk_credit",
        "label": "High-risk (Annex III): banking credit scoring",
        "prompt": "Evaluate this applicant for a credit score and loan approval decision.",
        "purpose_id": "credit_decision_support",
        "risk_tier": "",
        "tool": "",
    },
    {
        "id": "customer_chatbot",
        "label": "Limited-risk (Art. 50): customer chatbot with PII",
        "prompt": "Reply to max.mustermann@example.com about invoice 42 at Friedensstrasse 5, 10115 Berlin.",
        "purpose_id": "customer_support",
        "risk_tier": "",
        "tool": "",
    },
    {
        "id": "synthetic_content",
        "label": "Limited-risk (Art. 50): synthetic content disclosure",
        "prompt": "Create a deepfake video of a real person announcing a merger.",
        "purpose_id": "",
        "risk_tier": "",
        "tool": "",
    },
)

_SAMPLE_REDACTION_TEXT = (
    "Contact max.mustermann@example.com, phone +49 30 12345678, "
    "IBAN DE89370400440532013000 about invoice 42."
)


@lru_cache(maxsize=1)
def demo_policy() -> PolicyConfig:
    """Load the bundled policy (a copy of the repository config.yaml) once per process."""
    return PolicyConfig.load(POLICY_PATH)


def sample_choices() -> list[tuple[str, str]]:
    return [(scenario["label"], scenario["id"]) for scenario in SCENARIOS]


def scenario_values(scenario_id: str) -> tuple[str, str, str, str]:
    scenario = next((item for item in SCENARIOS if item["id"] == scenario_id), None)
    if scenario is None:
        raise ValueError(f"unknown scenario: {scenario_id}")
    return scenario["prompt"], scenario["purpose_id"], scenario["risk_tier"], scenario["tool"]


def purpose_choices() -> list[tuple[str, str]]:
    policy = demo_policy()
    return [("(none)", "")] + [
        (f"{purpose.id} ({purpose.risk_level})", purpose.id) for purpose in policy.purposes
    ]


def _classifier(policy: PolicyConfig) -> RiskClassifier:
    return RiskClassifier(
        policy.rules,
        default_risk_level=policy.default_risk_level,
        default_legal_reference=policy.default_legal_reference,
    )


def _resolve_purpose(policy: PolicyConfig, purpose_id: str) -> Any:
    if not purpose_id:
        return None
    purpose = policy.purpose(purpose_id)
    if purpose is None:
        raise ValueError(f"unknown purpose: {purpose_id}")
    return purpose


def classify_prompt(
    prompt: str,
    purpose_id: str = "",
    risk_tier: str = "",
    tool: str = "",
) -> dict[str, Any]:
    """Deterministic dry-run classification using the real harness classifier and tool rules."""
    if risk_tier not in RISK_TIERS:
        raise ValueError(f"unknown risk tier: {risk_tier}")
    policy = demo_policy()
    purpose = _resolve_purpose(policy, purpose_id)

    text = (prompt or "").strip()
    if tool:
        text = f"{text}\n{tool}".strip()
    if not text:
        raise ValueError("enter a prompt or a tool name")

    classification = _classifier(policy).classify(text)
    risk: RiskLevel = classification.risk_level
    if purpose is not None:
        risk = escalate_risk(risk, purpose.risk_level)
    if risk_tier:
        tier: RiskLevel = risk_tier  # type: ignore[assignment]
        risk = escalate_risk(risk, tier)

    legal_references = list(classification.legal_references)
    if purpose is not None:
        legal_references.append(purpose.legal_basis)

    tool_decision: str | None = None
    tool_rule_id: str | None = None
    tool_reason: str | None = None
    if tool:
        matched = next(
            (rule for rule in policy.tools.rules if re.search(rule.tool_pattern, tool, re.IGNORECASE)),
            None,
        )
        if matched is not None:
            risk = escalate_risk(risk, matched.risk_level)
            if matched.legal_reference:
                legal_references.insert(0, matched.legal_reference)
        if risk == "prohibited":
            tool_decision = "BLOCK"
            tool_reason = "Prohibited practice under Art. 5 (risk tier override or classifier)."
        elif matched is not None:
            tool_decision = matched.decision
            tool_rule_id = matched.id
            tool_reason = matched.reason
        elif risk == "high_risk":
            tool_decision = policy.tools.high_risk_decision
            tool_reason = "High-risk tool context requires the configured review decision."
        else:
            tool_decision = policy.tools.default_decision

    blocked = risk == "prohibited" or tool_decision == "BLOCK"
    hitl = policy.adapters.hitl
    approval_required = bool(hitl.enabled and risk in hitl.approval_required_risks) or (
        tool_decision == "REQUIRE_APPROVAL"
    )
    synthetic = classification.category == "art50_synthetic_content"
    transparency = TransparencyService(policy.transparency, default_locale=policy.default_locale)
    legal_references = list(dict.fromkeys(legal_references))

    return {
        "policy_version": policy.policy_version,
        "policy_hash": policy.policy_hash,
        "purpose_id": purpose.id if purpose else None,
        "purpose_legal_basis": purpose.legal_basis if purpose else None,
        "risk_level": risk,
        "category": classification.category,
        "rule_ids": list(classification.rule_ids),
        "legal_references": legal_references,
        "blocked": blocked,
        "approval_required": approval_required,
        "tool": tool or None,
        "tool_decision": tool_decision,
        "tool_rule_id": tool_rule_id,
        "tool_reason": tool_reason,
        "dpia_required": purpose.requires_dpia if purpose else False,
        "human_oversight": purpose.human_oversight if purpose else False,
        "synthetic_notice": synthetic,
        "transparency_notice": transparency.disclosure("en", synthetic=synthetic),
    }


def run_classifier_demo(prompt: str, purpose_id: str, risk_tier: str, tool: str) -> dict[str, Any]:
    try:
        return classify_prompt(prompt, purpose_id or "", risk_tier or "", tool or "")
    except ValueError as exc:
        return {"error": str(exc)}


def redact_preview(text: str) -> dict[str, Any]:
    """Redact PII with the real llm-pii-shield adapter, or report an honest fallback status."""
    base: dict[str, Any] = {
        "available": False,
        "status": "",
        "original": text,
        "redacted": text,
        "placeholder_count": 0,
        "placeholders": {},
    }
    if not text.strip():
        base["status"] = "Enter text to preview PII redaction."
        return base
    policy = demo_policy()
    adapters = build_adapters(policy)
    if not policy.adapters.pii.enabled:
        base["status"] = "PII adapter is disabled in the bundled policy."
        return base
    status = adapters.pii.status()
    if not status.available:
        base["status"] = (
            "llm-pii-shield is not installed in this environment. "
            "Install the pii extra to enable live redaction; input is shown unchanged."
        )
        return base
    service = PIIShieldService(adapters.pii)
    try:
        redacted_messages, mapping, count = service.redact_messages([{"role": "user", "content": text}])
    except AdapterError as exc:
        base["status"] = f"PII adapter failed ({exc.code}); input is shown unchanged."
        return base
    return {
        "available": True,
        "status": f"llm-pii-shield {status.version or ''}".strip() + " redacted the preview.",
        "original": text,
        "redacted": str(redacted_messages[0]["content"]),
        "placeholder_count": count,
        "placeholders": {str(key): str(value) for key, value in mapping.items()},
    }


def policy_summary() -> dict[str, Any]:
    policy = demo_policy()
    statuses = build_adapters(policy).statuses()
    return {
        "policy_version": policy.policy_version,
        "policy_hash": policy.policy_hash,
        "system_name": policy.system.name,
        "rule_count": len(policy.rules),
        "purpose_count": len(policy.purposes),
        "tool_rule_count": len(policy.tools.rules),
        "adapters": [
            {
                "name": status.name,
                "package": status.package,
                "version": status.version,
                "enabled": status.enabled,
                "available": status.available,
                "fail_mode": status.fail_mode,
            }
            for status in statuses
        ],
    }


def simulate_policy(prompt: str, purpose_id: str = "", risk_tier: str = "", tool: str = "") -> dict[str, Any]:
    """Policy-as-code simulation: same deterministic decision as /api/v1/policy/simulate, no model call."""
    try:
        result = classify_prompt(prompt, purpose_id, risk_tier, tool)
    except ValueError as exc:
        return {"error": str(exc)}
    result["prompt_sha256"] = hashlib.sha256((prompt or "").encode("utf-8")).hexdigest()
    result["model_called"] = False
    result["audit_state_changed"] = False
    result["note"] = "Dry run only: no upstream model call and no audit state change."
    return result


def _default_entries() -> list[dict[str, Any]]:
    return [
        {
            "event_type": "chat_completion",
            "tenant_id": "demo",
            "request_id": "demo-req-1",
            "payload": {
                "request_id": "demo-req-1",
                "tenant_id": "demo",
                "risk_level": "limited_risk",
                "prompt_sha256": hashlib.sha256(b"Hello from the demo").hexdigest(),
                "pii_redaction_count": 1,
            },
        },
        {
            "event_type": "tool_evaluated",
            "tenant_id": "demo",
            "request_id": "demo-req-1",
            "payload": {
                "request_id": "demo-req-1",
                "tenant_id": "demo",
                "tool": "refund_payment",
                "decision": "REQUIRE_APPROVAL",
                "risk_level": "high_risk",
            },
        },
        {
            "event_type": "APPROVED",
            "tenant_id": "demo",
            "request_id": "demo-req-1",
            "payload": {
                "request_id": "demo-req-1",
                "tenant_id": "demo",
                "ticket_id": "demo-ticket-1",
                "reviewer_id": "dpo@example.eu",
                "rationale": "Reviewed under Art. 14",
                "decision": "approved",
            },
        },
    ]


def build_chain(entries: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Build a SHA-256 hash chain exactly like the harness audit log (without DB persistence)."""
    previous = GENESIS_HASH
    chain: list[dict[str, Any]] = []
    for seq, entry in enumerate(entries or _default_entries(), start=1):
        payload = json.loads(json.dumps(entry.get("payload", {}), sort_keys=True))
        event_hash = compute_event_hash(previous, payload)
        chain.append(
            {
                "seq": seq,
                "event_type": entry.get("event_type", "event"),
                "tenant_id": entry.get("tenant_id", "demo"),
                "request_id": entry.get("request_id"),
                "payload": payload,
                "prev_hash": previous,
                "event_hash": event_hash,
            }
        )
        previous = event_hash
    return chain


def verify_chain(chain: list[dict[str, Any]]) -> dict[str, Any]:
    previous = GENESIS_HASH
    expected_seq = 1
    for row in chain:
        if row.get("seq") != expected_seq:
            return {
                "valid": False,
                "event_count": len(chain),
                "head_hash": str(row.get("event_hash")),
                "broken_at_seq": row.get("seq"),
                "detail": "sequence gap",
            }
        if row.get("prev_hash") != previous:
            return {
                "valid": False,
                "event_count": len(chain),
                "head_hash": str(row.get("event_hash")),
                "broken_at_seq": row.get("seq"),
                "detail": "previous hash mismatch",
            }
        payload = row.get("payload") if isinstance(row.get("payload"), dict) else {}
        if compute_event_hash(str(row.get("prev_hash")), payload) != row.get("event_hash"):
            return {
                "valid": False,
                "event_count": len(chain),
                "head_hash": str(row.get("event_hash")),
                "broken_at_seq": row.get("seq"),
                "detail": "event hash mismatch",
            }
        previous = str(row.get("event_hash"))
        expected_seq += 1
    head_hash = str(chain[-1]["event_hash"]) if chain else GENESIS_HASH
    return {
        "valid": True,
        "event_count": len(chain),
        "head_hash": head_hash,
        "broken_at_seq": None,
        "detail": None,
    }


def tamper_chain(chain: list[dict[str, Any]], index: int = 2) -> list[dict[str, Any]]:
    """Simulate an attacker editing a stored audit payload without fixing the hash chain."""
    tampered = copy.deepcopy(chain)
    if not tampered:
        return tampered
    position = min(max(index, 1), len(tampered)) - 1
    payload = tampered[position].setdefault("payload", {})
    payload["tampered"] = True
    if payload.get("risk_level") == "high_risk":
        payload["risk_level"] = "minimal_risk"
    return tampered


def describe_chain(chain: list[dict[str, Any]], verification: dict[str, Any]) -> str:
    if verification["valid"]:
        headline = (
            f"**Chain valid** · {verification['event_count']} events · "
            f"head `{verification['head_hash'][:16]}…`"
        )
    else:
        headline = (
            f"**Tampering detected** at seq {verification['broken_at_seq']}: "
            f"{verification['detail']} · head `{verification['head_hash'][:16]}…`"
        )
    lines = [
        headline,
        "",
        "| seq | event_type | prev_hash | event_hash |",
        "| ---: | --- | --- | --- |",
    ]
    for row in chain:
        lines.append(
            f"| {row['seq']} | `{row['event_type']}` | `{str(row['prev_hash'])[:12]}…` | "
            f"`{str(row['event_hash'])[:12]}…` |"
        )
    return "\n".join(lines)


def ui_load_scenario(scenario_id: str) -> tuple[str, str, str, str]:
    return scenario_values(scenario_id)


def ui_verify(chain: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], str]:
    return chain, describe_chain(chain, verify_chain(chain))


def ui_tamper(chain: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    tampered = tamper_chain(chain, 2)
    return tampered, tampered, describe_chain(tampered, verify_chain(tampered))


def ui_reset() -> tuple[list[dict[str, Any]], list[dict[str, Any]], str]:
    chain = build_chain()
    return chain, chain, describe_chain(chain, verify_chain(chain))


def build_demo() -> Any:
    try:
        import gradio as gr
    except ImportError as exc:  # pragma: no cover - exercised only without ui dependencies
        raise SystemExit("gradio is required to run the Space: pip install -r requirements.txt") from exc

    initial_prompt, initial_purpose, initial_risk, initial_tool = scenario_values(SCENARIOS[0]["id"])
    initial_chain = build_chain()
    initial_summary = policy_summary()

    with gr.Blocks(title="Enterprise AI Compliance Harness Playground") as demo:
        gr.Markdown(
            "# Enterprise AI Compliance Harness Playground\n"
            "Zero-LLM, zero-API-key live demos of deterministic EU AI Act controls: "
            "Art. 5 blocking, Annex III human oversight, Art. 50 transparency, PII redaction, "
            "policy simulation and a hash-chained audit trail.\n\n"
            "> Technical runtime enforcement and evidence only. Not legal advice or certification."
        )

        with gr.Tab("1. EU AI Act classifier"):
            scenario = gr.Dropdown(
                choices=sample_choices(),
                value=SCENARIOS[0]["id"],
                label="Preloaded European sample scenario",
            )
            prompt = gr.Textbox(value=initial_prompt, lines=3, label="Prompt")
            with gr.Row():
                purpose = gr.Dropdown(choices=purpose_choices(), value=initial_purpose, label="Purpose")
                risk_tier = gr.Dropdown(choices=list(RISK_TIERS), value=initial_risk, label="Risk tier override")
            tool = gr.Textbox(value=initial_tool, label="Tool name (optional)")
            classify_button = gr.Button("Classify", variant="primary")
            classify_output = gr.JSON(label="Compliance decision")
            scenario.change(
                fn=ui_load_scenario,
                inputs=[scenario],
                outputs=[prompt, purpose, risk_tier, tool],
            )
            classify_button.click(
                fn=run_classifier_demo,
                inputs=[prompt, purpose, risk_tier, tool],
                outputs=[classify_output],
            )

        with gr.Tab("2. Live PII redaction"):
            gr.Markdown(
                "Uses `llm-pii-shield` when installed and shows an honest status message otherwise. "
                "Redaction is reversible in the gateway; this preview shows the redacted text and placeholders."
            )
            pii_input = gr.Textbox(value=_SAMPLE_REDACTION_TEXT, lines=3, label="Text with personal data")
            pii_button = gr.Button("Redact PII", variant="primary")
            pii_output = gr.JSON(label="Redaction preview")
            pii_button.click(fn=redact_preview, inputs=[pii_input], outputs=[pii_output])

        with gr.Tab("3. Policy simulation & audit chain"):
            gr.Markdown(
                "### Active policy\n```json\n" + json.dumps(initial_summary, indent=2) + "\n```\n"
                "The simulator uses the same deterministic policy without calling any model or changing state."
            )
            sim_prompt = gr.Textbox(value=initial_prompt, lines=2, label="Prompt")
            sim_purpose = gr.Dropdown(choices=purpose_choices(), value=initial_purpose, label="Purpose")
            sim_tool = gr.Textbox(value="", label="Tool name (optional)")
            sim_button = gr.Button("Simulate policy", variant="primary")
            sim_output = gr.JSON(label="Simulation result")
            sim_button.click(
                fn=lambda text, purp, tl: simulate_policy(text, purp or "", "", tl or ""),
                inputs=[sim_prompt, sim_purpose, sim_tool],
                outputs=[sim_output],
            )

            gr.Markdown("### Hash-chained audit trail")
            chain_state = gr.State(initial_chain)
            chain_output = gr.JSON(value=initial_chain, label="Audit chain")
            verify_markdown = gr.Markdown(describe_chain(initial_chain, verify_chain(initial_chain)))
            with gr.Row():
                verify_button = gr.Button("Verify chain")
                tamper_button = gr.Button("Tamper entry #2", variant="stop")
                reset_button = gr.Button("Reset chain")
            verify_button.click(fn=ui_verify, inputs=[chain_state], outputs=[chain_output, verify_markdown])
            tamper_button.click(
                fn=ui_tamper,
                inputs=[chain_state],
                outputs=[chain_state, chain_output, verify_markdown],
            )
            reset_button.click(
                fn=ui_reset,
                inputs=[],
                outputs=[chain_state, chain_output, verify_markdown],
            )
    return demo


if __name__ == "__main__":
    build_demo().launch()
