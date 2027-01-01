# Enterprise AI Compliance Harness

[![CI](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/ci.yml)
[![Latest release](https://img.shields.io/github/v/release/miladsaraf/enterprise-ai-compliance-harness)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-1f3a5f.svg)](https://www.python.org/)

**Self-hosted EU AI Act (Regulation (EU) 2024/1689) and GDPR runtime enforcement and evidence gateway.**

The harness sits in front of any OpenAI-compatible model endpoint and enforces AI Act obligations inside the request path: prohibited-practice blocking, human approval for high-risk use, reversible PII redaction, RAG grounding gates, tool-call governance, transparency disclosure, streaming and a tamper-evident hash-chained audit trail. Compliance teams get runtime controls and signed evidence packs; legal teams keep their own counsel.

> **Disclaimer:** This software is a technical runtime enforcement and evidence layer. It is **not** legal advice, a legal opinion, or a regulatory certification. Risk rules, purposes, tool policies and disclosures in `config.yaml` are configurable engineering defaults. Qualified legal counsel remains responsible for conformity assessments, DPIA decisions and regulatory filings.

---

## Quickstart

```bash
# Local (Python 3.12+, uv)
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e ".[all]"
export OPENAI_API_KEY=sk-... UPSTREAM_BASE_URL=https://api.openai.com/v1
.venv/bin/ai-harness --config config.yaml check-config
.venv/bin/ai-harness --config config.yaml serve   # API :8080, console at /console/

# Docker Compose (app + PostgreSQL 16 + OpenTelemetry Collector + Jaeger)
cp .env.example .env && docker compose up --build

# Python SDK
from compliance_harness import ComplianceGateway
async with ComplianceGateway("http://127.0.0.1:8080") as gw:
    reply = await gw.chat("Contact max@example.com about invoice 42.", metadata={"purpose_id": "customer_support"})
    print(reply["choices"][0]["message"]["content"], reply["compliance"]["risk_level"])
```

---

## Architecture

```mermaid
flowchart LR
    C["Client / Console / SDK"] --> S["Security middleware<br/>auth, RBAC, rate limit, headers"]
    S --> R["Risk classifier<br/>Art. 5 / Annex III / Art. 50"]
    R -->|"prohibited"| B["403 block + audit"]
    R -->|"high_risk"| H["Art. 14 approval queue"]
    R -->|"limited / minimal"| P["PII redaction"]
    H -->|"approved"| P
    P --> U["Upstream OpenAI-compatible model<br/>JSON or SSE streaming"]
    U --> X["PII restoration + RAG gate + Art. 50 disclosure"]
    X --> A["Hash-chained audit + metrics"]
    A --> O["OpenAI-compatible response"]
    A --> E["Signed evidence pack ZIP"]
    H --> Q["Reviewer queue / Console"]
```

More detail: [docs/architecture.md](docs/architecture.md).

---

## What is in v1.0.0

| Area | Capability |
| --- | --- |
| Gateway | `POST /api/v1/chat/completions` (OpenAI-compatible, localized `compliance` block and headers), real `stream: true` SSE with pre-stream gates and placeholder-safe PII restoration |
| Security | Hashed API keys (`ai-harness keys create/list/revoke`), roles `admin`/`reviewer`/`auditor`/`client`, `auth.mode: disabled \| required`, tenant isolation on audit, approvals, tools and reports, token-bucket rate limiting, security headers |
| Policy as code | Versioned `PolicyBundle` YAML, Pydantic validation, regex/keyword hooks, tool rules, tenant overrides, Art. 6(3) exception records; `policy validate \| diff \| hash`; dry-run `POST /api/v1/policy/simulate` |
| Human oversight | Persistent tenant-scoped approval queue (`/api/v1/approvals`), `agent-approval` gate, approve/reject with reviewer ID and rationale, approval latency metrics |
| Privacy | Reversible PII redaction before inference and restoration after inference (`llm-pii-shield`); hash-only audit content by default |
| RAG gate | Grounding, citation and prompt-injection checks (`rag-grounding-gate`) |
| Tool governance | `POST /api/v1/tools/evaluate` returns `ALLOW`, `BLOCK` or `REQUIRE_APPROVAL`; arguments redacted before storage |
| Evidence | Signed compliance evidence pack (`GET /api/v1/reports/bundle`, `ai-harness report bundle/verify-bundle`): manifest, Annex IV draft, Art. 49 register, audit chain + proof, CBOM, FRIA checklist, disclaimer |
| Audit | Concurrency-safe SHA-256 hash chain with optional HMAC signatures, tenant scoping, verification endpoint and CLI |
| Console | Zero-build European Web Console at `/console`: sign-in, role/tenant badge, Policy Simulator, approval filters/drawer/decisions, Audit & Evidence tab, DE/EN/FR, light/dark |
| Observability | Prometheus `/metrics`, OpenTelemetry traces, structured JSON logs |
| Persistence | SQLite (zero-setup) or PostgreSQL 16 via async SQLAlchemy + Alembic migrations |
| Deployment | Multi-stage Dockerfile, Compose stack (Postgres + OTel + Jaeger), Helm chart with non-root read-only container, probes, HPA, PDB, Ingress, Secret refs |
| Supply chain | CI (lint, types, tests, YAML/policy/Helm validation); release workflow on `v*` tags (sdist/wheel, SPDX SBOM, GHCR image with provenance) |

---

## Integrated ecosystem packages

Five companion packages are optional extras (`pii`, `rag`, `hitl`, `pqc`, `edge`, `all`, `postgres`). Each adapter is toggled in `config.yaml`, reports its live version on `/api/v1/health`, and follows `fail_mode: closed | open`.

| Package | Extra | Role in the harness |
| --- | --- | --- |
| `llm-pii-shield` | `pii` | Reversible PII detection and redaction before inference, restoration after inference |
| `rag-grounding-gate` | `rag` | Grounding score, citation and prompt-injection gate for RAG responses |
| `agent-approval` | `hitl` | Human-in-the-loop gate and filesystem bridge backing the approval queue |
| `pqc-cbom-scan` | `pqc` | Post-quantum cryptography scan rendered as CycloneDX CBOM in reports and evidence packs |
| `llm-edge-runtime` | `edge` | Edge/budget-aware runtime adapter for model routing decisions |

---

## Web Console

The console is served at `/console/` with no build step and no external CDN requests.

- **Sign-in and context:** optional API key sign-in (key kept in `sessionStorage`), visible role and tenant badge when auth is enabled.
- **Overview and purposes:** health, adapter state, policy version, Art. 49 register.
- **Policy Simulator:** run prompts against the deterministic classifier, PII preview and Art. 14/50 decisions without calling an upstream model.
- **Approvals:** filter by status and risk tier, open a detail drawer, approve or reject with reviewer rationale.
- **Audit & Evidence:** verify the audit chain, refresh a live `/metrics` snapshot and download the signed evidence pack ZIP.
- **Languages and theme:** DE/EN/FR with automated translation-key parity tests, light and dark mode.

---

## Documentation

| Document | Content |
| --- | --- |
| [Architecture](docs/architecture.md) | Request flow, components, data model, deployment modes |
| [EU AI Act Mapping](docs/eu-ai-act-mapping.md) | Art. 5, 6(3), 14, 49, 50, Annex III/IV controls and timelines |
| [Security and RBAC](docs/security-and-rbac.md) | Auth modes, roles, tenant isolation, rate limits, headers, hardening |
| [Policy as Code](docs/policy-as-code.md) | PolicyBundle schema, validation, diff, simulator, exceptions, overrides |
| [Deployment](docs/deployment.md) | Local, Docker Compose, PostgreSQL, Kubernetes Helm, observability |
| [SDK and CLI](docs/sdk-and-cli.md) | Python SDK, CLI commands, API overview, streaming example |
| [Benchmarks](docs/benchmarks.md) | Method, hardware context and measured gateway overhead |
| [Runbook](docs/runbook.md) | Backup, key rotation, audit verification, evidence export, incident response |

Project governance: [SECURITY.md](SECURITY.md), [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), [CHANGELOG.md](CHANGELOG.md).

---

## Honest limitations

| Area | Limitation |
| --- | --- |
| Risk classification | Deterministic regex/keyword rules are configurable engineering defaults, not a legal determination; operator and counsel must validate rules for each use case |
| Legal effect | The harness is technical enforcement and evidence, not legal advice, a conformity assessment, CE marking, DPIA or FRIA completion |
| PII detection | Depends on `llm-pii-shield`; may miss context-dependent or novel identifiers and can over-redact; test on representative data |
| PII restoration | Restores placeholders in responses; if an application removes artifacts or uses unsupported custom formats, test restoration end to end |
| Streaming | Compliance gate decisions occur before streaming; RAG checks in streaming mode operate on the assembled response path as configured |
| Rate limiting | Default in-memory token bucket is per process; use a shared backend (for example Redis, via the limiter interface) for multi-replica quotas |
| Audit chain | Hash chaining detects row changes within a database; it does not prevent an administrator from deleting or replacing the whole database. Anchor exported chain heads or evidence packs externally |
| Signing key | HMAC signatures protect manifest and event integrity only if `AIH_AUDIT_SIGNING_KEY` is kept secret and rotated carefully; rotating it affects verification of older packs |
| CBOM | Real CycloneDX output requires `pqc-cbom-scan`; without it the pack contains an explicit unavailability note, not a scan result |
| Tenants | Isolation is enforced in API queries and audit scoping; a shared database administrator can still access all rows — separate databases or schemas where required |
| Docker | Docker CLI was not available on the development machine, so the image and Compose stack were not run locally; CI validates YAML and the release workflow builds the image |
| Web Console | Requires JavaScript; served same-origin without external assets; intended as an operator console, not a multi-user identity provider (API keys only) |
| Benchmarks | In-process ASGI numbers measure framework and pipeline overhead with a deterministic mock upstream; they exclude real model and network latency |

---

## License

MIT — see [LICENSE](LICENSE).

> **Disclaimer:** This software is a technical runtime enforcement and evidence layer. It is not legal advice, a legal opinion, or a regulatory certification. See [docs/eu-ai-act-mapping.md](docs/eu-ai-act-mapping.md) for scope and limitations.
