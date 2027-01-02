from __future__ import annotations

from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram, generate_latest

CONTENT_TYPE = CONTENT_TYPE_LATEST


class HarnessMetrics:
    """Prometheus metrics with a dedicated registry per application instance.

    Labels are restricted to enums (risk level, verdict, decision, surface, method, status).
    Prompts, responses, API keys and tenant identifiers never appear as labels.
    """

    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        self.requests = Counter(
            "aih_http_requests_total",
            "HTTP requests handled by the harness.",
            ["surface", "method", "status"],
            registry=self.registry,
        )
        self.compliance_requests = Counter(
            "aih_compliance_requests_total",
            "Compliance pipeline requests by risk tier.",
            ["risk_level"],
            registry=self.registry,
        )
        self.art5_blocks = Counter(
            "aih_art5_blocks_total",
            "Requests blocked as prohibited practices under Art. 5.",
            registry=self.registry,
        )
        self.hitl_pending_tickets = Gauge(
            "aih_hitl_pending_tickets",
            "Current number of pending human-approval tickets.",
            registry=self.registry,
        )
        self.hitl_decisions = Counter(
            "aih_hitl_decisions_total",
            "Human-approval decisions by outcome.",
            ["decision"],
            registry=self.registry,
        )
        self.hitl_decision_latency = Histogram(
            "aih_hitl_decision_latency_seconds",
            "Seconds between ticket creation and human decision.",
            registry=self.registry,
        )
        self.pii_redactions = Counter(
            "aih_pii_redactions_total",
            "PII placeholders created by redaction.",
            registry=self.registry,
        )
        self.rag_verdicts = Counter(
            "aih_rag_gate_verdicts_total",
            "RAG grounding gate verdicts.",
            ["verdict"],
            registry=self.registry,
        )
        self.upstream_latency = Histogram(
            "aih_upstream_latency_seconds",
            "Upstream model latency in seconds.",
            registry=self.registry,
        )
        self.auth_rejections = Counter(
            "aih_auth_rejections_total",
            "Authentication and authorization rejections by reason.",
            ["reason"],
            registry=self.registry,
        )
        self.rate_limit_rejections = Counter(
            "aih_rate_limit_rejections_total",
            "Requests rejected by tenant rate limiting.",
            registry=self.registry,
        )
        self.tool_evaluations = Counter(
            "aih_tool_evaluations_total",
            "Tool governance decisions by outcome.",
            ["decision"],
            registry=self.registry,
        )
        self.webhook_deliveries = Counter(
            "aih_webhook_deliveries_total",
            "Webhook delivery outcomes (delivered, failed_attempt, dead_letter, retried).",
            ["event", "outcome"],
            registry=self.registry,
        )

    def render(self) -> bytes:
        return generate_latest(self.registry)
