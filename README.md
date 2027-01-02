**[English](README.md)** | [Deutsch](README.de.md) | [Français](README.fr.md) | [Italiano](README.it.md) | [Español](README.es.md)

<p align="center">
  <img src="docs/assets/logo.svg" alt="Enterprise AI Compliance Harness logo" width="460">
</p>

# Enterprise AI Compliance Harness

![Enterprise AI Compliance Harness architecture banner](docs/assets/banner.svg)

> **Try the live interactive demo in your browser:** [Interactive Compliance Demo](https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/) — five EU AI Act scenarios, deterministic classification, a reversible PII redaction diff and a SHA-256 audit chain with a tamper button. No install, no account and no server required.

[![CI](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/ci.yml)
[![Release](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/release.yml/badge.svg)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/releases/latest)
[![Docs](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/docs.yml/badge.svg)](https://miladsaraf.github.io/enterprise-ai-compliance-harness/)
[![PyPI](https://img.shields.io/pypi/v/enterprise-ai-compliance-harness)](https://pypi.org/project/enterprise-ai-compliance-harness/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-1f3a5f.svg)](https://www.python.org/)
[![GHCR](https://img.shields.io/badge/GHCR-ghcr.io%2Fmiladsaraf%2Fenterprise--ai--compliance--harness-2496ed?logo=github)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/pkgs/container/enterprise-ai-compliance-harness)

**Self-hosted EU AI Act (Regulation (EU) 2024/1689) and GDPR runtime enforcement and evidence gateway.**

The harness sits in front of any OpenAI-compatible model endpoint and enforces AI Act obligations inside the request path: prohibited-practice blocking, human approval for high-risk use, reversible PII redaction, RAG grounding gates, tool-call governance, transparency disclosure, streaming and a tamper-evident hash-chained audit trail. Compliance teams get runtime controls and signed evidence packs; legal teams keep their own counsel.

> **Disclaimer:** This software is a technical runtime enforcement and evidence layer. It is **not** legal advice, a legal opinion, or a regulatory certification. Risk rules, purposes, tool policies and disclosures in `config.yaml` are configurable engineering defaults. Qualified legal counsel remains responsible for conformity assessments, DPIA decisions and regulatory filings.

---

## Quickstart

```bash
# Install (PyPI release)
pip install enterprise-ai-compliance-harness

# Optional: install all ecosystem adapters (PII, RAG, HITL, PQC, edge)
pip install "enterprise-ai-compliance-harness[all]"

# One-command zero-key demo: offline mock upstream + sample EU AI Act data
# Console: http://127.0.0.1:8080/console/  |  API: http://127.0.0.1:8080/api/v1/health
ai-harness demo

# Production gateway (OpenAI-compatible upstream)
export OPENAI_API_KEY=sk-... UPSTREAM_BASE_URL=https://api.openai.com/v1
ai-harness --config config.yaml check-config
ai-harness --config config.yaml serve   # API :8080, console at /console/

# Docker Compose (app + PostgreSQL 16 + OpenTelemetry Collector + Jaeger)
cp .env.example .env && docker compose up --build

# Python SDK (synchronous client)
from compliance_harness import ComplianceGateway
with ComplianceGateway("http://127.0.0.1:8080") as gateway:
    reply = gateway.chat(
        [{"role": "user", "content": "Contact max@example.com about invoice 42."}],
        purpose_id="customer_support",
        locale="en",
    )
    print(reply["choices"][0]["message"]["content"], reply["compliance"]["risk_level"])

# Zero-LLM playground (Hugging Face Space source in hf_space/)
pip install -r hf_space/requirements.txt && python hf_space/app.py
```

Developing from a source checkout (contributors only)? See [CONTRIBUTING.md](CONTRIBUTING.md) for the editable install (`uv pip install -e ".[all,dev]"`).

---

## Who is this for?

| Audience | What you get |
| --- | --- |
| Platform and AI engineers | Drop-in OpenAI-compatible `base_url`, one-command `ai-harness demo`, copy-paste SDK and framework examples, built-in MCP server and a dry-run policy simulator |
| Security and GRC teams | Runtime Art. 5 blocking, Art. 14 human approval, reversible PII redaction, hash-chained audit, GDPR Art. 30 RoPA, signed evidence packs, signed alert webhooks and keyless signed container images |
| Enterprise architects | Self-hosted gateway on SQLite or PostgreSQL, Helm chart, OpenTelemetry and Prometheus, versioned policy bundles for banking, HR, healthcare, SaaS support and minimal GDPR |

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

More detail: [docs/architecture.md](docs/architecture.md). Full documentation site: <https://miladsaraf.github.io/enterprise-ai-compliance-harness/>.

---

## Visual tour

All screenshots below were captured from a live `ai-harness demo` server and the static playground with Chromium at 2x device scale (no mockups, no fabricated data). The terminal snapshot `cli-demo.svg` contains verbatim output from real `ai-harness` command runs.

| Executive Scorecard (light) | Executive Scorecard (dark) |
| --- | --- |
| ![Executive Scorecard light](docs/assets/console-overview-light.png) | ![Executive Scorecard dark](docs/assets/console-overview-dark.png) |

| Policy Simulator | Approval Queue |
| --- | --- |
| ![Policy Simulator](docs/assets/console-simulator.png) | ![Approval queue with ticket drawer](docs/assets/console-approvals.png) |

| Audit & Evidence (verified chain + checkpoint) | Mobile view (390x844) |
| --- | --- |
| ![Audit and Evidence](docs/assets/console-audit.png) | ![Mobile console](docs/assets/console-mobile.png) |

| Interactive Playground (valid chain) | Interactive Playground (tampered chain caught) |
| --- | --- |
| ![Playground valid chain](docs/assets/playground-valid.png) | ![Playground tampered chain](docs/assets/playground-tampered.png) |

![CLI verification demo](docs/assets/cli-demo.svg)

Architecture diagram: [docs/assets/architecture.svg](docs/assets/architecture.svg). Brand assets: [docs/assets/logo.svg](docs/assets/logo.svg) and [docs/assets/logo-mark.svg](docs/assets/logo-mark.svg). Social preview: [docs/assets/social-preview.svg](docs/assets/social-preview.svg).

Full documentation site: <https://miladsaraf.github.io/enterprise-ai-compliance-harness/>.

---

## What is in v2.0.0

**New in v2.0.0:** shared Redis rate-limit backend for multi-replica deployments, signed audit checkpoints with external anchoring, persistent webhook delivery log and retry queue, full sync + async + streaming Python SDK, PostgreSQL 16 and Playwright Chromium smoke jobs in CI, and the complete visual asset pack.

| Area | Capability |
| --- | --- |
| Multi-replica | `rate_limit.backend: memory \| redis` with `rate_limit.redis_url`: the Redis token bucket runs as one atomic Lua script using Redis `TIME`, so every replica shares one tenant quota (`pip install "enterprise-ai-compliance-harness[redis]"`) |
| Audit anchoring | Signed audit checkpoints (`GET /api/v1/audit/checkpoint`, `ai-harness audit checkpoint --out`, `ai-harness audit verify-checkpoint` against the live DB or `--bundle`) detect truncation and full database replacement; recommended anchoring cadence in `docs/runbook.md` |
| Webhooks | Optional HMAC-SHA256-signed alert webhooks for `art5.blocked`, `hitl.pending` and `audit.tamper_detected` with a persistent `webhook_deliveries` log (Alembic revision `0002_webhook_deliveries`), `GET /api/v1/webhooks/deliveries`, `ai-harness webhooks list \| retry-failed` and `aih_webhook_deliveries_total` metrics |
| SDK | `ComplianceGateway` (sync) and `AsyncComplianceGateway` (async) with `chat`, `chat_stream` typed SSE iterator, `simulate_policy`, approvals (`list_approvals`, `get_approval`, `approve`, `reject`), `evaluate_tool`, `verify_audit`, `audit_checkpoint`, `purposes`, `health`, inventory, RoPA and evidence bundle download |
| Adoption | `ai-harness demo` zero-key offline demo, five industry policy packs in `policies/`, framework examples in `examples/`, built-in MCP server (`ai-harness mcp-serve`) with `classify_eu_ai_act`, `simulate_policy` and `verify_audit_chain` |
| Enterprise trust | GDPR Art. 30 RoPA (`GET /api/v1/reports/ropa`, `ai-harness report ropa`, `ropa_article30.json` in the evidence pack); keyless Cosign-signed GHCR image |
| Gateway | `POST /api/v1/chat/completions` (OpenAI-compatible, localized `compliance` block and headers), real `stream: true` SSE with pre-stream gates and placeholder-safe PII restoration |
| Security | Hashed API keys (`ai-harness keys create/list/revoke`), constant-time digest checks, roles `admin`/`reviewer`/`auditor`/`client`, `auth.mode: disabled \| required`, tenant isolation on audit, approvals, tools and reports, token-bucket rate limiting, security headers; presented invalid or revoked keys are rejected even when auth mode is disabled |
| Policy as code | Versioned `PolicyBundle` YAML, Pydantic validation, regex/keyword hooks, tool rules, tenant overrides, Art. 6(3) exception records; `policy validate \| diff \| hash`; dry-run `POST /api/v1/policy/simulate` |
| Human oversight | Persistent tenant-scoped approval queue (`/api/v1/approvals`), `agent-approval` gate, approve/reject with reviewer ID and rationale, approval latency metrics |
| Privacy | Reversible PII redaction before inference and restoration after inference (`llm-pii-shield`); hash-only audit content by default |
| RAG gate | Grounding, citation and prompt-injection checks (`rag-grounding-gate`) |
| Tool governance | `POST /api/v1/tools/evaluate` returns `ALLOW`, `BLOCK` or `REQUIRE_APPROVAL`; arguments redacted before storage |
| Evidence | Signed compliance evidence pack (`GET /api/v1/reports/bundle`, `ai-harness report bundle/verify-bundle`): manifest, Annex IV draft, Art. 49 register, audit chain + proof, CBOM, FRIA checklist, disclaimer; bundle verification rejects unlisted files, duplicate entries, oversized archives and path traversal |
| Audit | Concurrency-safe SHA-256 hash chain with optional HMAC signatures, tenant scoping, verification endpoint and CLI, and signed checkpoints for external chain-head anchoring; mid-stream client aborts append a `stream_aborted` event and keep the chain valid |
| Console | Zero-build European Web Console at `/console`: **Executive Scorecard** landing tab with inline SVG charts (risk-tier bars, Art. 14 approval donut, RAG verdicts, Art. 5 / PII / audit KPIs), live audit-chain badge, quick actions (sample scenario, verify chain, evidence bundle, GDPR Art. 30 RoPA), 5-adapter health matrix, sign-in, role/tenant badge, Policy Simulator with one-click **sample scenarios**, approval filters/drawer/decisions, Audit & Evidence tab, **DE/EN/FR/IT/ES**, light/dark |
| Playground | Zero-server [Interactive Compliance Demo](https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/) and self-contained `hf_space/` Gradio Space (zero LLM, zero API key): deterministic EU AI Act classifier with European sample scenarios, live PII redaction/restore diff, policy simulation and a hash-chain demo with a working tamper button |
| Ecosystem | Exported contract in [`docs/openapi.json`](docs/openapi.json) with drift test, dependency-free TypeScript client in [`clients/typescript/`](clients/typescript/README.md), **Rule Plugin SDK** (`compliance_harness.plugins`) with protocol, registry, entry-point discovery and safe fallback; YAML policies stay unchanged |
| Visuals | Complete asset pack in `docs/assets/`: live Chromium screenshots of the console (overview light/dark, mobile, simulator, approvals, audit), playground valid/tampered states, verbatim CLI terminal snapshot `cli-demo.svg`, architecture diagram and 1280×640 social preview |
| Observability | Prometheus `/metrics` (no prompts, PII or tenant IDs in labels), OpenTelemetry traces, structured JSON logs |
| Persistence | SQLite (zero-setup) or PostgreSQL 16 via async SQLAlchemy + Alembic migrations |
| Deployment | Multi-stage Dockerfile, Compose stack (Postgres + OTel + Jaeger), Helm chart with non-root read-only container, probes, HPA, PDB, Ingress, Secret refs |
| Supply chain | CI (lint, types, tests, PostgreSQL 16 migration/integration job, Playwright Chromium browser smoke job, YAML/policy/Helm validation); release workflow on `v*` tags (sdist/wheel, SPDX SBOM, keyless Cosign-signed GHCR image with provenance); docs workflow builds MkDocs strictly and deploys GitHub Pages |
| Documentation | English, German, French, Italian and Spanish READMEs, MkDocs Material site, `llms.txt` index, `CITATION.cff`, contributor templates and Dependabot |

---

## Integrated ecosystem packages

Five companion packages are optional extras (`pii`, `rag`, `hitl`, `pqc`, `edge`, `all`, `postgres`, `docs`). Each adapter is toggled in `config.yaml`, reports its live version on `/api/v1/health`, and follows `fail_mode: closed | open`.

| Package | Extra | Role in the harness |
| --- | --- | --- |
| `llm-pii-shield` | `pii` | Reversible PII detection and redaction before inference, restoration after inference |
| `rag-grounding-gate` | `rag` | Grounding score, citation and prompt-injection gate for RAG responses |
| `agent-approval` | `hitl` | Human-in-the-loop gate and filesystem bridge backing the approval queue |
| `pqc-cbom-scan` | `pqc` | Post-quantum cryptography scan rendered as CycloneDX CBOM in reports and evidence packs |
| `llm-edge-runtime` | `edge` | Edge/budget-aware runtime adapter for model routing decisions |

---

## Industry policy packs and framework integrations

Five validated `PolicyBundle` files live in [`policies/`](policies/README.md):

| Pack | File | Focus |
| --- | --- | --- |
| Banking (EU) | [`policies/banking-eu.yaml`](policies/banking-eu.yaml) | Credit scoring, fraud/AML review, Annex III human oversight, strict PII |
| HR & Recruitment (EU) | [`policies/hr-recruitment-eu.yaml`](policies/hr-recruitment-eu.yaml) | CV screening, interview scoring, mandatory human review |
| Healthcare (EU) | [`policies/healthcare-eu.yaml`](policies/healthcare-eu.yaml) | Triage support, strict health-data redaction, high grounding threshold |
| SaaS Support (EU) | [`policies/saas-support-eu.yaml`](policies/saas-support-eu.yaml) | Customer support chatbot, Art. 50 disclosure, balanced latency |
| Minimal GDPR | [`policies/minimal-gdpr.yaml`](policies/minimal-gdpr.yaml) | Lightweight GDPR + PII + audit trail starter |

Validate and run any pack with `ai-harness policy validate policies/banking-eu.yaml` and `ai-harness --config policies/banking-eu.yaml serve`. Copy-paste integration examples for the OpenAI Python SDK, LangChain, LiteLLM and CrewAI-style agents live in [`examples/`](examples/): `openai_sdk.py`, `langchain_example.py`, `crewai_or_agents.py` and `litellm_config.yaml`.

## Verify the signed container image

Release images are signed keyless with Sigstore Cosign in GitHub Actions. Verify a release tag:

```bash
cosign verify ghcr.io/miladsaraf/enterprise-ai-compliance-harness:v2.0.0 \
  --certificate-identity-regexp '^https://github\.com/miladsaraf/enterprise-ai-compliance-harness/\.github/workflows/release\.yml@refs/tags/v.*$' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

---

## Interactive Playground and Web Console

**Hugging Face Space (`hf_space/`)** — a self-contained Gradio app ready to deploy with no model provider and no API key:

- Deterministic EU AI Act classifier with preloaded scenarios: prohibited social scoring (Art. 5), recruitment CV screening and banking credit scoring (Annex III), customer chatbot with PII, synthetic content disclosure (Art. 50).
- Live PII redaction preview using `llm-pii-shield` when installed, with an honest fallback status otherwise.
- Policy-as-code simulation plus a SHA-256 hash-chained audit trail with **Verify chain**, **Tamper entry #2** (shows the exact broken sequence) and **Reset chain**.

**Web Console (`/console/`)** — served same-origin with no build step and no external CDN requests:

- **Sign-in and context:** optional API key sign-in (key kept in `sessionStorage`), visible role and tenant badge when auth is enabled.
- **Overview and purposes:** health, adapter state, policy version, Art. 49 register.
- **Policy Simulator:** load a sample scenario in one click, then run prompts against the deterministic classifier, PII preview and Art. 14/50 decisions without calling an upstream model.
- **Approvals:** filter by status and risk tier, open a detail drawer, approve or reject with reviewer rationale.
- **Audit & Evidence:** verify the audit chain, refresh a live `/metrics` snapshot, download an audit checkpoint and the signed evidence pack ZIP.
- **Languages and theme:** DE/EN/FR/IT/ES with automated translation-key parity tests, light and dark mode; deep links `?lang=&theme=&tab=&sample=&verify=&ticket=` open a specific view or approval ticket directly.

---

## Benchmarks

Measured locally with `benchmarks/run_gateway_bench.py` (in-process ASGI client with a deterministic mock upstream — framework and pipeline overhead only; real model and network latency are excluded). Context: Apple M2, 8 CPUs, macOS 27.3 arm64, CPython 3.12.4, 150 iterations after 20 warmup, repository `config.yaml` with SQLite audit persistence and rate limiting disabled.

| Mode | p50 (ms) | p95 (ms) | p99 (ms) | Requests/s |
| --- | ---: | ---: | ---: | ---: |
| `baseline_pass_through` | 0.064 | 0.100 | 0.316 | 6114.87 |
| `full_compliance` | 1.469 | 1.627 | 1.907 | 671.90 |
| `streaming` | 1.653 | 1.803 | 1.898 | 598.27 |

Full method, mean/min/max values and reproduction steps: [docs/benchmarks.md](docs/benchmarks.md). Numbers vary with machine load and hardware.

---

## Documentation

| Document | Content |
| --- | --- |
| [Documentation site](https://miladsaraf.github.io/enterprise-ai-compliance-harness/) | Published MkDocs Material site (GitHub Pages) |
| [Architecture](docs/architecture.md) | Request flow, components, data model, deployment modes |
| [EU AI Act Mapping](docs/eu-ai-act-mapping.md) | Art. 5, 6(3), 14, 49, 50, Annex III/IV controls and timelines |
| [Security and RBAC](docs/security-and-rbac.md) | Auth modes, roles, tenant isolation, rate limits, headers, hardening |
| [Policy as Code](docs/policy-as-code.md) | PolicyBundle schema, validation, diff, simulator, exceptions, overrides |
| [Deployment](docs/deployment.md) | Local, Docker Compose, PostgreSQL, Kubernetes Helm, GHCR image visibility, observability |
| [SDK and CLI](docs/sdk-and-cli.md) | Python SDK, CLI commands, API overview, streaming example |
| [Benchmarks](docs/benchmarks.md) | Method, hardware context and measured gateway overhead |
| [Runbook](docs/runbook.md) | Backup, key rotation, audit verification, evidence export, incident response |

Project metadata: [llms.txt](llms.txt), [CITATION.cff](CITATION.cff), [CHANGELOG.md](CHANGELOG.md), [SECURITY.md](SECURITY.md), [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

Other languages: [Deutsch](README.de.md) · [Français](README.fr.md) · [Italiano](README.it.md) · [Español](README.es.md).

---

## Honest limitations

| Area | Limitation |
| --- | --- |
| Risk classification | Deterministic regex/keyword rules are configurable engineering defaults, not a legal determination; operator and counsel must validate rules for each use case |
| Legal effect | The harness is technical enforcement and evidence, not legal advice, a conformity assessment, CE marking, DPIA or FRIA completion |
| PII detection | Depends on `llm-pii-shield`; may miss context-dependent or novel identifiers and can over-redact; test on representative data |
| PII restoration | Restores placeholders in responses; if an application removes artifacts or uses unsupported custom formats, test restoration end to end |
| Streaming | Compliance gate decisions occur before streaming; RAG checks in streaming mode operate on the assembled response path as configured |
| Rate limiting | The default in-memory token bucket is per process. Use `rate_limit.backend: redis` with the optional `redis` extra for shared multi-replica quotas; a Redis outage is not masked by a local fallback |
| Audit chain | Hash chaining detects row changes within a database; it does not prevent an administrator from deleting or replacing the whole database. Export signed checkpoints and anchor them outside the database host (Object Lock / WORM / protected git), and verify with `ai-harness audit verify-checkpoint` |
| Signing key | HMAC signatures protect manifest and event integrity only if `AIH_AUDIT_SIGNING_KEY` is kept secret and rotated carefully; rotating it affects verification of older packs |
| CBOM | Real CycloneDX output requires `pqc-cbom-scan`; without it the pack contains an explicit unavailability note, not a scan result |
| Tenants | Isolation is enforced in API queries and audit scoping; a shared database administrator can still access all rows — separate databases or schemas where required |
| Docker | Docker CLI was not available on the development machine, so the image and Compose stack were not run locally; CI validates YAML and the release workflow builds and publishes the image |
| Web Console | Requires JavaScript; served same-origin without external assets; intended as an operator console, not a multi-user identity provider (API keys only) |
| Playground | `hf_space/` is validated by unit tests on its handlers; the hosted Space UI itself is not deployed or visually checked from this repository |
| Demo mode | `ai-harness demo` uses an in-process deterministic mock upstream and SQLite; it is for local evaluation, not production traffic |
| Webhooks | Delivery is asynchronous with bounded retries; failed deliveries are persisted as `dead_letter` rows and re-sent only by an explicit `ai-harness webhooks retry-failed` run. Payloads contain event metadata only, never prompts or PII |
| MCP server | `ai-harness mcp-serve` uses stdio JSON-RPC 2.0 and exposes read/simulate tools only; it does not call a model or change audit state |
| Benchmarks | In-process ASGI numbers measure framework and pipeline overhead with a deterministic mock upstream; they exclude real model and network latency |

---

## License

MIT — see [LICENSE](LICENSE).

> **Disclaimer:** This software is a technical runtime enforcement and evidence layer. It is not legal advice, a legal opinion, or a regulatory certification. See [docs/eu-ai-act-mapping.md](docs/eu-ai-act-mapping.md) for scope and limitations.
