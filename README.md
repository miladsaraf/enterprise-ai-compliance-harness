# Enterprise AI Compliance Harness

**Runtime enforcement and evidence layer for the EU AI Act (Regulation (EU) 2024/1689) and GDPR.**

`enterprise-ai-compliance-harness` sits in front of any OpenAI-compatible model endpoint and enforces AI Act obligations in the request path. Every chat completion goes through risk classification, prohibited-practice blocking, human approval for high-risk use, reversible PII redaction, grounding gates for RAG answers, transparency disclosure and an immutable hash-chained audit record.

It is built for platform, security and compliance teams that need technical controls and verifiable evidence, not slideware.

> **Disclaimer:** This software is a technical runtime enforcement and evidence layer. It is **not** legal advice, a legal opinion, or a regulatory certification. Risk classifications, rules and purpose metadata in `config.yaml` are configurable engineering defaults. Qualified legal counsel remains responsible for conformity assessments, DPIA decisions and regulatory filings.

---

## Milestone 1 scope

| Capability | Status |
| --- | --- |
| OpenAI-compatible gateway (`POST /api/v1/chat/completions`) | Implemented |
| Deterministic EU AI Act risk classifier (Art. 5, Annex I/III, Art. 50) | Implemented |
| Purpose register (Art. 49 / Art. 6(3)) + DPIA and oversight flags | Implemented |
| Reversible PII redaction before inference and restoration after (GDPR Art. 25/32) | Implemented via `llm-pii-shield` |
| RAG grounding, citation and prompt-injection gate | Implemented via `rag-grounding-gate` |
| Human-in-the-loop approval gate and emergency halt (Art. 14) | Implemented via `agent-approval` |
| Cryptographic inventory / CycloneDX CBOM evidence | Implemented via `pqc-cbom-scan` |
| Local edge runtime profile and stack detection | Implemented via `llm-edge-runtime` |
| Hash-chained audit log with optional HMAC signatures and `/api/v1/audit/verify` | Implemented |
| Typer CLI (`ai-harness`), Python SDK (`ComplianceGateway`, `PolicyConfig`) | Implemented |
| Localization `de` / `en` / `fr` with locale negotiation | Implemented |
| CORS + OpenAPI + localized error payloads for the European Web Console | Ready |
| Web Console UI (Milestone 3) | Not in this milestone |

All five ecosystem packages are optional extras. The gateway detects at runtime what is installed, reports live versions on `/api/v1/health`, and applies each adapter's `fail_mode` (`closed` or `open`).

---

## Architecture

```mermaid
flowchart TD
    A["Client / Web Console / SDK"] --> B["POST /api/v1/chat/completions"]
    B --> C["Locale negotiation (de / en / fr) + purpose resolution"]
    C --> D{"Risk classification<br/>Art. 5 / Annex III / Art. 50"}
    D -->|prohibited| E["403 block + audit event"]
    D -->|limited / minimal| G["PII redaction (llm-pii-shield)"]
    D -->|high_risk| F["Human approval gate (agent-approval, Art. 14)"]
    F -->|pending / denied| X["202 pending or 403 denied + audit event"]
    F -->|approved| G
    G --> H["Upstream OpenAI-compatible model"]
    H --> I["PII restoration in response"]
    I --> J{"RAG chunks present?"}
    J -->|yes| K["Grounding gate (rag-grounding-gate)"]
    J -->|no| L["Art. 50 transparency disclosure"]
    K -->|passed| L
    K -->|failed| M["422 block + audit event"]
    L --> N["Hash-chained audit record (SHA-256 / HMAC)"]
    N --> O["OpenAI-compatible response + compliance block"]
```

```text
Client / Web Console / SDK
          │  OpenAI-compatible HTTP
          ▼
┌──────────────────────────────────────────────────────────────────────┐
│  Enterprise AI Compliance Harness (FastAPI)                          │
│                                                                      │
│  1. Locale negotiation (de / en / fr) + purpose resolution           │
│  2. Risk classification (Art. 5 / Annex III / Art. 50)               │
│  3. Prohibited practice → 403 stop + audit event                     │
│  4. High-risk → human approval gate (Art. 14)                        │
│  5. PII redaction → placeholders only leave the trust boundary       │
│  6. Upstream OpenAI-compatible model call                            │
│  7. PII restoration in the model response                            │
│  8. RAG grounding / citation / injection gate                        │
│  9. Art. 50 transparency disclosure in body and headers              │
│ 10. SHA-256 hash-chained audit record (optional HMAC signature)      │
└──────────────────────────────────────────────────────────────────────┘
          │
          ▼
  Upstream model (OpenAI, Azure, vLLM, Ollama, …)
```

```text
config.yaml
src/compliance_harness/
├── __init__.py          # ComplianceGateway, PolicyConfig
├── cli.py               # ai-harness (Typer)
├── config.py            # Pydantic Settings + policy SHA-256 hash
├── main.py              # FastAPI app factory, lifespan, middleware, error handlers
├── sdk.py               # Python SDK client
├── i18n/                # de.yaml, en.yaml, fr.yaml + loader.py
├── api/routes/          # gateway.py, audit.py, register.py, health.py
├── core/                # classifier.py, models.py, transparency.py, exceptions.py
├── services/
│   ├── pii_shield.py    # PII redaction/restoration service
│   ├── router.py        # Compliance pipeline + upstream client
│   └── adapters/        # protocols.py, pii.py, rag.py, hitl.py, pqc.py, edge.py
├── db/                  # database.py (async SQLAlchemy 2.0), tables.py
└── telemetry/           # audit.py (structlog + OpenTelemetry spans + hash chain)
```

---

## Quick start

Requirements: Python 3.12+, `uv`.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[all]"
source .venv/bin/activate
```

With plain `pip` the install command is `pip install -e ".[all]"` (Python 3.12+).

Optional extras:

| Extra | Package | Import |
| --- | --- | --- |
| `pii` | `llm-pii-shield>=0.6.0` | `llm_pii_shield` |
| `rag` | `rag-grounding-gate>=0.5.0` | `rag_eval_gate` |
| `hitl` | `agent-approval>=0.5.0` | `agent_approval` |
| `pqc` | `pqc-cbom-scan>=0.3.0` | `pqc_cbom_scan` |
| `edge` | `llm-edge-runtime>=1.0.0` | `llm_edge_runtime` |
| `all` | all five | — |

Install only what you need, for example `uv pip install -e ".[pii,hitl]"`. Adapters for missing packages report `installed: false` on `/api/v1/health` and follow their configured `fail_mode`.

Configure the upstream endpoint in `config.yaml`:

```yaml
upstream:
  base_url: "https://api.openai.com/v1"   # or http://127.0.0.1:11434/v1 (Ollama), vLLM, …
  api_key_env: "OPENAI_API_KEY"
  default_model: "gpt-4o-mini"
```

Validate the configuration and start the gateway:

```bash
ai-harness check-config
ai-harness serve --host 127.0.0.1 --port 8080
```

---

## API

### `POST /api/v1/chat/completions`

OpenAI-compatible request with optional compliance metadata.

```bash
curl -s http://127.0.0.1:8080/api/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Accept-Language: de" \
  -H "X-AI-Purpose: customer_support" \
  -d '{
    "model": "gpt-4o-mini",
    "messages": [{"role": "user", "content": "Kontaktieren Sie max.mustermann@example.com zu Rechnung 42."}],
    "metadata": {"purpose_id": "customer_support", "rag_chunks": ["...optional retrieval context..."]}
  }'
```

Compliance fields accepted in `metadata` (or via headers):

| Field | Header | Meaning |
| --- | --- | --- |
| `purpose_id` | `X-AI-Purpose` | Must exist in the configured purpose register. |
| `locale` | `X-AI-Locale` | `de`, `en` or `fr`. Falls back to `Accept-Language`, then `default_locale`. |
| `rag_chunks` | — | Retrieved context; enables the grounding gate for the answer. |
| `require_approval` | — | Forces the human approval gate regardless of risk level. |
| `subject_id` | — | Pseudonymous subject reference recorded in the audit payload. |

Response extensions (in addition to standard `id`, `model`, `choices`, `usage`):

```json
{
  "compliance": {
    "request_id": "…",
    "locale": "de",
    "risk_level": "limited_risk",
    "category": "art50_interactive_ai",
    "rule_ids": [],
    "legal_references": ["Art. 50(1) Regulation (EU) 2024/1689"],
    "purpose_id": "customer_support",
    "dpia_required": false,
    "human_oversight": false,
    "pii_redaction_count": 1,
    "pii_restored": true,
    "rag": null,
    "approval": null,
    "transparency_notice": "Diese Antwort wurde von einem KI-System erzeugt …",
    "audit_seq": 1,
    "audit_hash": "…",
    "adapter_warnings": []
  }
}
```

Response headers: `X-Request-Id`, `X-AI-Risk-Level`, `X-AI-Disclosure`, `X-AI-Audit-Hash`. A pending approval returns `202` with `X-AI-Approval-Id` and an OpenAI-style error envelope (`code: approval_pending`).

Error codes: `prohibited_practice` (403), `purpose_unknown` (400), `invalid_request` (400), `approval_pending` (202), `approval_denied` (403), `grounding_failed` (422), `adapter_unavailable` (503), `adapter_failed` (502), `upstream_failed` (502), `audit_failed` (500). Messages are localized; structured details stay in `error.compliance`.

### `GET /api/v1/health`

Service status, version, loaded policy SHA-256 hash, audit signature mode and the live adapter matrix (`package`, `import_name`, `installed`, `available`, `version`, `enabled`, `fail_mode`, `detail`).

### `GET /api/v1/register/purposes`

Purpose register JSON for Art. 49 / Art. 6(3): purpose id, localized name and description, risk level, legal basis, DPIA requirement, human oversight flag and data categories.

### `GET /api/v1/audit/verify`

Recomputes the full audit chain and returns `valid`, `event_count`, `head_hash`, `signature_mode`, and `broken_at_seq` with a reason when the chain is broken.

---

## CLI

```text
ai-harness [--config config.yaml] serve [--host H] [--port P] [--reload]
ai-harness [--config config.yaml] check-config
ai-harness [--config config.yaml] audit verify [--json]
ai-harness [--config config.yaml] inspect [TEXT] [--json]
ai-harness [--config config.yaml] export-register [--locale de|en|fr] [--output FILE]
```

- `check-config` validates the YAML, compiles every classifier regex and prints the policy hash and adapter matrix. Invalid configuration exits with code 1.
- `inspect` shows the active policy and adapters, or classifies a prompt: `ai-harness inspect "Rank candidates for our hiring decision"`.
- `audit verify` verifies the SQLite audit database and exits non-zero on tampering.
- `export-register` writes the Art. 49 purpose register as JSON.

---

## Python SDK

```python
from compliance_harness import ComplianceGateway, PolicyConfig

gateway = ComplianceGateway("http://127.0.0.1:8080")
reply = gateway.chat(
    [{"role": "user", "content": "Kontaktieren Sie max.mustermann@example.com zu Rechnung 42."}],
    purpose_id="customer_support",
    locale="de",
)
print(reply["choices"][0]["message"]["content"])
print(reply["compliance"]["risk_level"], reply["compliance"]["audit_hash"])
print(gateway.verify_audit())

policy = PolicyConfig.load("config.yaml")
print(policy.policy_hash)
```

`GatewayError` exposes `status_code` and the parsed error payload (including `approval_pending` details).

---

## Adapters and fail modes

Each adapter in `config.yaml` can be toggled independently with `enabled` and `fail_mode`.

| Adapter | Package | Default `fail_mode` | Used for |
| --- | --- | --- | --- |
| `pii` | `llm-pii-shield` | `closed` | Redact PII/secrets before the upstream call, restore placeholders in the answer. |
| `rag` | `rag-grounding-gate` | `closed` | Block ungrounded numbers/URLs, missing citations and prompt-injection attempts in retrieved chunks. |
| `hitl` | `agent-approval` | `closed` | Pause high-risk requests in a file-backed approval queue; emergency halt/resume. |
| `pqc` | `pqc-cbom-scan` | `open` | Post-quantum readiness inventory and CycloneDX CBOM generation. |
| `edge` | `llm-edge-runtime` | `open` | Hardware profile, runtime plan and local stack detection. |

`fail_mode: closed` blocks the request with a localized error when an enabled adapter is missing, misconfigured or throws. `fail_mode: open` continues and records a warning in `compliance.adapter_warnings` and the audit event. The risk-level defaults are `closed` for `prohibited` and `high_risk`, and `open` for `limited_risk` and `minimal_risk` (`fail_mode_by_risk`).

### Human approval workflow

When a request is `high_risk` (or sets `require_approval: true`), the harness writes a pending request to `adapters.hitl.directory/pending/<approval_id>.json` and waits up to `timeout_seconds`.

To approve or deny, place a decision file in `decided/<approval_id>.json`:

```json
{"approved": true, "approver": "dpo@example.com", "comment": "Reviewed under Art. 14"}
```

Approved requests continue through the pipeline. Denied requests return `403`. Timed-out requests return `202` with the approval id and stay auditable. The approval gate writes its own HMAC-capable audit log to `adapters.hitl.audit_path` via `agent-approval`.

---

## Audit evidence

The audit database (`service.database_url`, SQLite by default) is append-only and hash-chained:

```text
event_hash = sha256(prev_hash + canonical_json(payload))
signature  = HMAC-SHA256(signing_key, prev_hash | event_hash | canonical_json(payload))
```

- Sequence numbers start at 1 and are contiguous; `prev_hash` links every row to its predecessor, starting from 64 zeros.
- Writes are serialized through an asyncio lock plus a unique sequence constraint, so concurrent requests cannot fork the chain.
- Set `AIH_AUDIT_SIGNING_KEY` to enable HMAC signatures; verification recomputes them when the key is present.
- `audit.store_content` is `false` by default: records store SHA-256 digests and compliance metadata, not prompt or response text (data minimisation).
- Events recorded: `chat_completion`, `policy_blocked`, `approval_pending`, `approval_denied`, `rag_blocked`, `upstream_error`.

Verify from the API (`GET /api/v1/audit/verify`) or the CLI (`ai-harness audit verify`).

---

## Configuration reference

`config.yaml` is validated at startup (Pydantic Settings, `extra="forbid"`). Environment variables use the `AIH_` prefix with `__` for nesting, for example `AIH_SERVICE__PORT=8081` or `AIH_UPSTREAM__BASE_URL=http://127.0.0.1:11434/v1`. Secrets are read from environment variables named in config (`api_key_env`, `signing_key_env`); they never enter the policy hash or the repository.

The policy SHA-256 hash covers: default locale and locales, default risk level and legal reference, `fail_mode_by_risk`, classifier rules, purposes, transparency texts, adapter configuration and audit settings. Any change to these values changes the hash reported by `/api/v1/health`, the purpose register and every audit row context.

### Legal mapping (engineering view)

| Regulation | Harness control |
| --- | --- |
| AI Act Art. 5 | Deterministic prohibited-practice rules; hard block with audit event. |
| AI Act Art. 6(2) / Annex I & III | High-risk classification rules; purpose-level escalation; HITL approval gate. |
| AI Act Art. 14 | Human approval for high-risk use; approval queue, approver identity and decision in audit trail. |
| AI Act Art. 26 / GDPR Art. 25, 32 | PII/secrets redaction before inference; hash-only audit records by default. |
| AI Act Art. 49 / Art. 6(3) | Purpose register API and CLI export. |
| AI Act Art. 50 | Localized disclosure in every response body and `X-AI-Disclosure` header; synthetic-content notice. |
| AI Act Art. 12 (record-keeping) | Append-only hash-chained audit log with verification endpoint. |
| GDPR Art. 35 | `requires_dpia` and `human_oversight` flags per purpose in the register. |
| Revised Product Liability Directive (EU) 2024/2853 | Tamper-evident evidence retention for model outputs and control decisions (disclosure, dates, control outcomes). |
| NIST IR 8547 / BSI TR-02102 (PQC readiness) | Optional `pqc-cbom-scan` adapter generates CycloneDX CBOM evidence. |

---

## Internationalization and Web Console readiness

- Message catalogues: `src/compliance_harness/i18n/de.yaml` (primary), `en.yaml`, `fr.yaml`.
- Locale negotiation: explicit `metadata.locale` / `X-AI-Locale` → `Accept-Language` with quality weights → `default_locale`.
- CORS origins are configured in `service.cors_origins`; response headers expose `X-Request-Id`, `X-AI-Risk-Level`, `X-AI-Disclosure` and `X-AI-Audit-Hash`.
- All error and register payloads are localized, structured and typed with OpenAPI schemas (`/docs`, `/openapi.json`) so the European Web Console (Milestone 3, `DE`/`EN`/`FR`, light/dark) can be built without backend changes.

---

## Development

```bash
uv pip install --python .venv/bin/python -e ".[all,dev]"
.venv/bin/python -m pytest -q
.venv/bin/ruff check src tests --select F,E9
```

The test suite exercises the real `llm-pii-shield`, `rag-grounding-gate`, `agent-approval`, `pqc-cbom-scan` and `llm-edge-runtime` integrations, concurrent audit writes, tamper detection, localized errors and the full HTTP pipeline against an in-process upstream.

## License

MIT © Milad Saraf
