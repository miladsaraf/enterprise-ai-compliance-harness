# Enterprise AI Compliance Harness

[![CI](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-1f3a5f.svg)](https://www.python.org/)

**Self-hosted EU AI Act (Regulation (EU) 2024/1689) and GDPR runtime compliance gateway.**
OpenAI-compatible API, CLI, Python SDK, European Web Console and a verifiable hash-chained audit trail.

The harness sits in front of any OpenAI-compatible model endpoint and enforces AI Act obligations inside the request path: prohibited-practice blocking, human approval for high-risk use, reversible PII redaction, RAG grounding gates, tool-call governance, transparency disclosure and an append-only audit chain. Compliance teams get runtime controls and evidence; legal teams keep their own counsel.

> **Disclaimer:** This software is a technical runtime enforcement and evidence layer. It is **not** legal advice, a legal opinion, or a regulatory certification. Risk rules, purposes, tool policies and disclosures in `config.yaml` are configurable engineering defaults. Qualified legal counsel remains responsible for conformity assessments, DPIA decisions and regulatory filings.

---

## What is in v0.3.0

| Area | Capability |
| --- | --- |
| Gateway | `POST /api/v1/chat/completions`, OpenAI-compatible, localized `compliance` block and headers |
| Risk classifier | Deterministic Art. 5 (prohibited), Annex I/III (high-risk) and Art. 50 (limited-risk) rules |
| Human oversight | Persistent approval queue (`/api/v1/approvals`), `agent-approval` gate, `APPROVED`/`REJECTED` audit events |
| PII protection | Reversible redaction before inference (`llm-pii-shield`), restoration after inference; hash-only audit records by default |
| RAG gate | Grounding, citation and prompt-injection checks (`rag-grounding-gate`) |
| Tool governance | `POST /api/v1/tools/evaluate` returns `ALLOW`, `BLOCK` or `REQUIRE_APPROVAL`; arguments are redacted before storage |
| Evidence | Annex IV-style inventory, hash-only audit export, CycloneDX CBOM (`pqc-cbom-scan`), audit chain verifier |
| Console | Minimal European Web Console at `/console` with `DE`/`EN`/`FR`, light/dark, wired to live endpoints |
| Audit | Concurrency-safe SHA-256 hash chain with optional HMAC signatures |
| Interfaces | Typer CLI (`ai-harness`), Python SDK (`ComplianceGateway`, `PolicyConfig`) |
| Ops | Multi-stage `Dockerfile`, `docker-compose.yml` (app + PostgreSQL 16 + OpenTelemetry Collector + Jaeger) |
| CI | GitHub Actions: `ruff`, `mypy`, `pytest` on Python 3.12 with `.[all,dev]` |

Five ecosystem packages are optional extras (`pii`, `rag`, `hitl`, `pqc`, `edge`, `all`, `postgres`). Each adapter can be toggled in `config.yaml`, reports its live version on `/api/v1/health`, and follows `fail_mode: closed | open`.

---

## Architecture

```mermaid
flowchart TD
    A["Client / Web Console / SDK"] --> B["POST /api/v1/chat/completions"]
    B --> C["Locale negotiation (de / en / fr) + purpose resolution"]
    C --> D{"Risk classification<br/>Art. 5 / Annex III / Art. 50"}
    D -->|prohibited| E["403 block + audit event"]
    D -->|limited / minimal| G["PII redaction (llm-pii-shield)"]
    D -->|high_risk| F["Approval queue + agent-approval gate (Art. 14)"]
    F -->|pending / rejected| X["202 pending or 403 denied + audit event"]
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
src/compliance_harness/
├── __init__.py          # ComplianceGateway, PolicyConfig
├── cli.py               # ai-harness (serve, check-config, audit, inspect, export-register, report)
├── config.py            # Pydantic Settings + policy SHA-256 hash
├── main.py              # FastAPI app factory, console mount, middleware, error handlers
├── sdk.py               # Python SDK client
├── i18n/                # de.yaml (primary), en.yaml, fr.yaml + loader.py
├── console/             # index.html, styles.css, app.js (no build step)
├── api/routes/          # gateway, audit, register, health, approvals, tools, reports
├── core/                # classifier, models, transparency, exceptions
├── services/
│   ├── router.py        # compliance pipeline + upstream client
│   ├── pii_shield.py    # redact/restore service
│   ├── approvals.py     # persistent ticket queue + agent-approval bridge
│   ├── tools.py         # tool-call governance
│   ├── reports.py       # inventory, audit export, CBOM
│   ├── register.py      # Art. 49 / 6(3) purpose register
│   └── adapters/        # protocols + pii, rag, hitl, pqc, edge
├── db/                  # async SQLAlchemy 2.0 models and engine
└── telemetry/           # audit hash chain, structlog, OpenTelemetry
```

---

## Quick start

Requirements: Python 3.12+ and [`uv`](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/miladsaraf/enterprise-ai-compliance-harness.git
cd enterprise-ai-compliance-harness
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[all]"
source .venv/bin/activate
```

With plain `pip`: `pip install -e ".[all]"`.

Optional extras:

| Extra | Package | Import | Used for |
| --- | --- | --- | --- |
| `pii` | `llm-pii-shield>=0.6.0` | `llm_pii_shield` | PII/secret redaction and restoration |
| `rag` | `rag-grounding-gate>=0.5.0` | `rag_eval_gate` | Grounding, citations, prompt-injection gate |
| `hitl` | `agent-approval>=0.5.0` | `agent_approval` | File-backed approval gate and halt control |
| `pqc` | `pqc-cbom-scan>=0.3.0` | `pqc_cbom_scan` | Post-quantum inventory and CycloneDX CBOM |
| `edge` | `llm-edge-runtime>=1.0.0` | `llm_edge_runtime` | Local hardware profile and runtime plan |
| `postgres` | `asyncpg>=0.29` | — | PostgreSQL driver for containers |
| `all` | all five adapters | — | Full adapter set |

Install only what you need, for example `uv pip install -e ".[pii,hitl]"`. Missing packages report `installed: false` on `/api/v1/health` and follow their configured `fail_mode`.

Point the gateway at your model in `config.yaml`:

```yaml
upstream:
  base_url: "https://api.openai.com/v1"   # or http://127.0.0.1:11434/v1 (Ollama), vLLM, …
  api_key_env: "OPENAI_API_KEY"
  default_model: "gpt-4o-mini"
```

Validate and start:

```bash
ai-harness check-config
ai-harness serve --host 127.0.0.1 --port 8080
```

Then open `http://127.0.0.1:8080/console/` for the Web Console, `http://127.0.0.1:8080/docs` for OpenAPI, or call the API directly.

---

## Web Console (`/console`)

The console is static HTML, CSS and vanilla JavaScript served directly by FastAPI. It needs no npm, node or build step.

- **Languages:** `DE` (default), `EN`, `FR`. Every label, status, empty state and action uses the selected language. The choice is stored in the browser.
- **Theme:** light and dark, stored in the browser.
- **Overview:** service facts, policy SHA-256 hash, audit chain integrity badge and the live adapter matrix with installed versions.
- **Purposes:** the localized Art. 49 / Art. 6(3) purpose register.
- **Approvals:** live approval queue with status filter; pending tickets can be approved or rejected with a reviewer ID and rationale.
- **Audit & Reports:** chain verification button plus export links for inventory (JSON/Markdown), audit export (JSON/Markdown) and CBOM (JSON).

All views read real API data. The console has no mock data and loads no external assets.

---

## Docker Compose quickstart

```bash
cp .env.example .env   # optional: set OPENAI_API_KEY, AIH_UPSTREAM__BASE_URL, signing keys
docker compose up --build
```

The stack starts:

| Service | Port | Purpose |
| --- | --- | --- |
| `app` | `8080` | Compliance gateway + Web Console (non-root user, healthcheck) |
| `db` | internal | PostgreSQL 16 (`AIH_SERVICE__DATABASE_URL` points to it) |
| `otel-collector` | `4317` | OpenTelemetry OTLP gRPC receiver |
| `jaeger` | `16686` | Trace UI |

Open `http://localhost:8080/console/` and `http://localhost:16686`.

**Honesty note:** Docker is not installed on the development host used for this release. `docker-compose.yml`, `ops/otel-collector.yaml` and the workflow YAML were validated with Python `yaml.safe_load`, and the application was run natively with `pytest` and `ai-harness serve`. The container image build and `docker compose up` were **not** executed here; verify them on a Docker host before production use.

---

## Sovereign / air-gapped example: Datanito-OSS-1 (1.5B)

The harness works with any local OpenAI-compatible runtime. For a fully local setup, serve a small open model such as **Datanito-OSS-1-1.5B** with `llm-edge-runtime` (or llama.cpp/Ollama) and keep all inference inside your network:

```yaml
# config.yaml excerpt
upstream:
  base_url: "http://127.0.0.1:11434/v1"
  api_key_env: "OPENAI_API_KEY"
  default_model: "Datanito-OSS-1-1.5B"
  timeout_seconds: 120.0
```

`llm-edge-runtime` supplies the hardware profile and runtime plan for the local host:

```python
from llm_edge_runtime import build_runtime_plan, detect_hardware

hardware = detect_hardware()
plan = build_runtime_plan(hardware, mode="balanced")
print(hardware.arch, plan.num_ctx, plan.ram_budget_gb)
```

Then use the harness SDK against the local gateway. Prompts are redacted before they reach the local model, and the audit record never contains raw PII:

```python
from compliance_harness import ComplianceGateway

gateway = ComplianceGateway("http://127.0.0.1:8080")
reply = gateway.chat(
    [{"role": "user", "content": "Fasse diese Anfrage zusammen: max.mustermann@example.com, Rechnung 42."}],
    purpose_id="internal_knowledge_assistant",
    locale="de",
)
print(reply["choices"][0]["message"]["content"])
print(reply["compliance"]["audit_hash"])
```

The edge adapter is reported on `/api/v1/health` (`edge`, package `llm-edge-runtime`). No data leaves the host when the upstream URL points to a local model.

---

## API cheat sheet

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/chat/completions` | OpenAI-compatible completion through the full compliance pipeline |
| `GET` | `/api/v1/health` | Status, version, policy SHA-256, adapter matrix |
| `GET` | `/api/v1/audit/verify` | Recompute and verify the full audit chain |
| `GET` | `/api/v1/register/purposes` | Localized Art. 49 / Art. 6(3) purpose register |
| `GET` | `/api/v1/approvals` | List tickets (`status=pending\|approved\|rejected`, `limit`, `offset`) |
| `GET` | `/api/v1/approvals/{ticket_id}` | One ticket |
| `POST` | `/api/v1/approvals/{ticket_id}/approve` | Approve with `reviewer_id` and optional `rationale`; writes `APPROVED` |
| `POST` | `/api/v1/approvals/{ticket_id}/reject` | Reject with `reviewer_id` and required `rationale`; writes `REJECTED` |
| `POST` | `/api/v1/tools/evaluate` | Tool/MCP governance: `ALLOW`, `BLOCK` or `REQUIRE_APPROVAL` |
| `GET` | `/api/v1/reports/inventory` | Annex IV summary (`format=json\|md`) |
| `GET` | `/api/v1/reports/audit-export` | Hash-only audit slice (`format=json\|md`, `limit`, `offset`) |
| `GET` | `/api/v1/reports/cbom` | CycloneDX CBOM JSON from the configured scan root |

**Chat request metadata** (`metadata` object or headers):

| Field | Header | Meaning |
| --- | --- | --- |
| `purpose_id` | `X-AI-Purpose` | Must exist in the purpose register |
| `locale` | `X-AI-Locale` | `de`, `en`, `fr`; falls back to `Accept-Language` then default |
| `rag_chunks` | — | Retrieved context; enables the grounding gate |
| `require_approval` | — | Forces the approval gate regardless of risk |
| `subject_id` | — | Pseudonymous subject reference stored in the audit payload |

**Error codes:** `prohibited_practice` (403), `purpose_unknown` (400), `invalid_request` (400), `approval_pending` (202), `approval_denied` (403), `approval_not_found` (404), `approval_conflict` (409), `grounding_failed` (422), `adapter_unavailable` (503), `adapter_failed` (502), `upstream_failed` (502), `audit_failed` (500), `report_unavailable` (501). Messages are localized; structured details stay in `error.compliance`.

### Chat example

```bash
curl -s http://127.0.0.1:8080/api/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Accept-Language: de" \
  -H "X-AI-Purpose: customer_support" \
  -d '{
    "messages": [{"role": "user", "content": "Kontaktieren Sie max.mustermann@example.com zu Rechnung 42."}]
  }'
```

### Tool governance example

```bash
curl -s http://127.0.0.1:8080/api/v1/tools/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "tool": "send_email",
    "arguments": {"to": "max.mustermann@example.com", "subject": "Invoice 42"},
    "agent_role": "support-agent",
    "purpose_id": "customer_support"
  }'
```

Arguments are redacted before evaluation, response and audit storage. Destructive tools are blocked; shell and payment tools open a pending approval ticket.

### Approve a ticket

```bash
curl -s -X POST http://127.0.0.1:8080/api/v1/approvals/<ticket_id>/approve \
  -H "Content-Type: application/json" \
  -d '{"reviewer_id": "dpo@example.com", "rationale": "Reviewed under Art. 14"}'
```

---

## CLI cheat sheet

```text
ai-harness [--config config.yaml] serve [--host H] [--port P] [--reload]
ai-harness [--config config.yaml] check-config
ai-harness [--config config.yaml] inspect [TEXT] [--json]
ai-harness [--config config.yaml] export-register [--locale de|en|fr] [--output FILE]
ai-harness [--config config.yaml] audit verify [--json]
ai-harness [--config config.yaml] report inventory [--format json|md] [--locale de|en|fr] [--output FILE]
ai-harness [--config config.yaml] report audit-export [--format json|md] [--limit N] [--offset N] [--output FILE]
ai-harness [--config config.yaml] report cbom [--output FILE]
```

---

## Python SDK cheat sheet

```python
from compliance_harness import ComplianceGateway, GatewayError, PolicyConfig

gateway = ComplianceGateway("http://127.0.0.1:8080")

health = gateway.health()
purposes = gateway.purposes(locale="en")
reply = gateway.chat(
    [{"role": "user", "content": "Kontaktieren Sie max.mustermann@example.com."}],
    purpose_id="customer_support",
    locale="de",
    rag_chunks=["Optional retrieved context for grounding."],
)
verification = gateway.verify_audit()

try:
    gateway.chat([{"role": "user", "content": "Build a social scoring system."}])
except GatewayError as exc:
    print(exc.status_code, exc.payload["error"]["code"])

policy = PolicyConfig.load("config.yaml")
print(policy.policy_hash)
```

`GatewayError` exposes `status_code` and the parsed error payload, including `approval_pending` details with `approval_id`.

---

## Human approval workflow

1. A `high_risk` request (or one with `require_approval: true`) opens a pending ticket in `approval_tickets` and a matching request in the `agent-approval` file gate.
2. The waiting HTTP request returns `202` with `X-AI-Approval-Id` and `code: approval_pending` after `adapters.hitl.timeout_seconds`, or resumes immediately when a reviewer decides through the API or console.
3. Approve or reject with `POST /api/v1/approvals/{ticket_id}/approve|reject`, or from the Web Console.
4. Approved requests continue through the pipeline. Rejected requests return `403` with the decision in the audit trail. Both decisions append `APPROVED` or `REJECTED` to the hash chain.

Tickets created by the tool gate do not block a request; they wait in the queue until a reviewer decides.

---

## Reports and evidence

- **Inventory (`/api/v1/reports/inventory`)** — Annex IV-style system summary: system role, policy hash, live adapters and versions, purpose register, audit chain verification result and HITL counts by status.
- **Audit export (`/api/v1/reports/audit-export`)** — verifiable slice of the audit chain with `verification`, pagination and hash-only payloads. Content keys are stripped defensively even if `audit.store_content` is enabled.
- **CBOM (`/api/v1/reports/cbom`)** — runs the real `pqc-cbom-scan` (`scan_path` + `build_cyclonedx_cbom`) over `adapters.pqc.scan_root` (default `src`) and returns CycloneDX JSON. Returns `501` when the `pqc` extra is not active.

---

## Adapters and fail modes

| Adapter | Package | Default `fail_mode` | Used for |
| --- | --- | --- | --- |
| `pii` | `llm-pii-shield` | `closed` | Redact PII/secrets before inference, restore placeholders in responses and tool arguments |
| `rag` | `rag-grounding-gate` | `closed` | Block ungrounded numbers/URLs, missing citations and prompt-injection attempts |
| `hitl` | `agent-approval` | `closed` | Human approval gate, approval file queue, emergency halt/resume |
| `pqc` | `pqc-cbom-scan` | `open` | CycloneDX CBOM and post-quantum readiness evidence |
| `edge` | `llm-edge-runtime` | `open` | Hardware profile, runtime plan and local stack detection |

`fail_mode: closed` blocks the request when an enabled adapter is missing, misconfigured or throws. `fail_mode: open` continues and records a warning in the response and audit event. Risk levels default to `closed` for `prohibited` and `high_risk`.

### Tool policy

`tools.rules` in `config.yaml` maps tool-name regexes to `ALLOW`, `BLOCK` or `REQUIRE_APPROVAL`, a risk level, a reason and an optional legal reference. `tools.default_decision` applies when no rule matches; `tools.high_risk_decision` applies when the effective risk (classifier, purpose or `risk_tier` override) is `high_risk`. A `prohibited` risk tier always blocks.

---

## Audit evidence

```text
event_hash = sha256(prev_hash + canonical_json(payload))
signature  = HMAC-SHA256(signing_key, prev_hash | event_hash | canonical_json(payload))
```

- Contiguous sequence numbers and `prev_hash` links from 64 zeros; concurrent appends are serialized by a lock and a unique sequence constraint.
- `AIH_AUDIT_SIGNING_KEY` enables HMAC signatures; `ai-harness audit verify` and `/api/v1/audit/verify` recompute them.
- `audit.store_content` is `false` by default: records store SHA-256 digests and compliance metadata, not prompt or response text.
- Recorded events: `chat_completion`, `policy_blocked`, `approval_pending`, `approval_denied`, `APPROVED`, `REJECTED`, `tool_evaluated`, `rag_blocked`, `upstream_error`.

---

## EU AI Act article mapping

| Requirement | Harness control |
| --- | --- |
| Art. 5 prohibited practices | Deterministic prohibited-practice rules; hard block, audit event, `prohibited_practice` error |
| Art. 6(1)/(2) + Annex I / III high-risk | High-risk rules, purpose escalation, tool `risk_tier` override; approval gate |
| Art. 9 risk management | Versioned policy hash; rule changes are visible in `/health`, register and audit context |
| Art. 12 record-keeping | Append-only hash-chained audit log, verification endpoint, hash-only export |
| Art. 14 human oversight | Persistent approval queue, `APPROVED`/`REJECTED` audit events, emergency halt/resume via adapter |
| Art. 26 deployer obligations | Purpose flags (`requires_dpia`, `human_oversight`), localizable disclosures, scoped CORS |
| Art. 49 / Art. 6(3) registration | Purpose register API, CLI export, console view, inventory report |
| Art. 50 transparency | Localized disclosure in every response body and `X-AI-Disclosure`; synthetic-content notice |
| Annex IV technical documentation | Inventory report with system role, policy hash, adapters, purposes, audit, HITL |
| GDPR Art. 5(1)(f), 25, 32 | PII/secrets redaction before inference and storage; data minimisation in audit payloads |
| GDPR Art. 35 | `requires_dpia` flag per purpose |
| Revised Product Liability Directive (EU) 2024/2853 | Tamper-evident audit records of control decisions and model interactions |
| NIST IR 8547 / BSI TR-02102 | Optional `pqc-cbom-scan` severity and CycloneDX CBOM evidence |

---

## Configuration reference

`config.yaml` is validated at startup (Pydantic Settings, `extra="forbid"`). Environment variables use the `AIH_` prefix with `__` nesting: `AIH_SERVICE__PORT`, `AIH_SERVICE__DATABASE_URL`, `AIH_UPSTREAM__BASE_URL`, `AIH_ADAPTERS__PII__FAIL_MODE`. Secrets are read from environment variables named in config and never enter the policy hash or the repository.

The policy SHA-256 covers locales, risk defaults, `fail_mode_by_risk`, classifier rules, purposes, transparency texts, adapters, audit settings, system metadata and tool policy. Any change to these values changes the hash in `/api/v1/health`, the purpose register, reports and audit context.

---

## Development and CI

```bash
uv pip install --python .venv/bin/python -e ".[all,dev,postgres]"
.venv/bin/ruff check .
.venv/bin/mypy src
.venv/bin/pytest -q
```

GitHub Actions (`.github/workflows/ci.yml`) runs the same three checks on Python 3.12 with `uv` for every push and pull request to `main`.

The test suite exercises the real `llm-pii-shield`, `rag-grounding-gate`, `agent-approval`, `pqc-cbom-scan` and `llm-edge-runtime` integrations, the approval API, tool governance, reports, console assets, concurrent audit writes, tamper detection, localized errors and the HTTP pipeline against an in-process upstream.

---

## Roadmap

- **v0.2.0** — persistent HITL approval API, tool-call governance, inventory/audit-export/CBOM reports, CI.
- **v0.3.0** — European Web Console (`DE`/`EN`/`FR`, light/dark), Docker Compose ops pack with OpenTelemetry, executive README.
- **Next** — policy signing and rotation, multi-tenant reviewer roles, configurable retry/stream responses, Helm chart.

## License

MIT © Milad Saraf
