# Changelog

All notable changes to the Enterprise AI Compliance Harness are documented in this file. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- **Minimal shield-check brand logo:** `docs/assets/logo-mark.svg` (icon and favicon) and `docs/assets/logo.svg` (horizontal lockup). The logo replaces the placeholder `§` glyph in the console and playground headers, and appears in the READMEs, docs site, banner, social preview and MkDocs theme.

### Changed

- **Console and playground refresh:** refined light and dark palettes, sticky header, clearer card and KPI hierarchy, hover/focus states, table row hover and reduced-motion support. Both surfaces follow the system colour scheme by default; the playground now persists the chosen theme.
- **Faster PostgreSQL CI job:** `tests/test_postgres_integration.py` overrides the HITL timeout to 1 second, so the pending-approval request returns in about one second instead of waiting for the 300-second default.
- Refreshed console and playground screenshots after the visual update.

## [2.0.0]

### Added

- **Shared Redis rate-limit backend (multi-replica ready):** `rate_limit.backend: memory | redis` and `rate_limit.redis_url` in `config.yaml`, with `redis_key_prefix` and `redis_timeout_seconds`. The Redis limiter (`RedisTokenBucketRateLimiter`) executes a single atomic Lua script using Redis `TIME`, so several replicas share one tenant quota. `memory` remains the zero-setup default. Install the optional extra with `pip install "enterprise-ai-compliance-harness[redis]"`.
- **Signed audit checkpoints:** `GET /api/v1/audit/checkpoint` returns `seq`, `head_hash`, `event_count`, `timestamp`, `policy_sha256`, `signature_mode`, `signature_algorithm` and an HMAC-SHA256 signature (when `AIH_AUDIT_SIGNING_KEY` is set). New CLI: `ai-harness audit checkpoint --out <path>` and `ai-harness audit verify-checkpoint <checkpoint.json>`; the verifier compares an archived checkpoint against the live database or an evidence bundle and reports truncation, replacement, signature mismatch and malformed checkpoints.
- **Persistent webhook delivery log and retry queue:** new `webhook_deliveries` table (Alembic revision `0002_webhook_deliveries`) storing event, URL, status (`pending` / `delivered` / `dead_letter`), HTTP status code, attempt count and metadata-only payload. New `GET /api/v1/webhooks/deliveries` (admin/auditor, tenant scoped), CLI `ai-harness webhooks list` and `ai-harness webhooks retry-failed`, and Prometheus counter `aih_webhook_deliveries_total{event,outcome}` (`delivered`, `failed`, `retry`, `retried`, `dead_letter`).
- **Full Python SDK (sync + async + streaming):** `ComplianceGateway` (synchronous) and `AsyncComplianceGateway` now cover `chat`, `chat_stream` (typed SSE chunk iterator), `simulate_policy`, `list_approvals`, `get_approval`, `approve`, `reject`, `evaluate_tool`, `verify_audit`, `audit_checkpoint`, `purposes`, `health`, `inventory_report`, `ropa_report` and `download_evidence_bundle`. Both classes are exported from `compliance_harness`.
- **CI PostgreSQL 16 and Playwright smoke jobs:** `.github/workflows/ci.yml` now runs a `postgres` job against `postgres:16` (Alembic upgrade, migration checks and PostgreSQL integration/audit concurrency tests) and a `browser-smoke` job that drives Chromium against `ai-harness demo` `/console/` (languages, themes, simulator, approvals, audit verification, mobile viewport) and the static interactive playground (scenarios, tamper detection, reset). `tests/test_postgres_integration.py` runs locally when `AIH_TEST_POSTGRES_URL` is set and skips otherwise.
- **Complete visual pack (`docs/assets/`):** `console-overview-light.png`, `console-overview-dark.png`, `console-mobile.png` (390x844), `console-simulator.png`, `console-approvals.png`, `console-audit.png`, `playground-valid.png`, `playground-tampered.png`, real-output terminal `cli-demo.svg`, refreshed `social-preview.svg` (v2.0.0) and a Visual Tour gallery in `README.md` and `docs/index.md`.
- **Console and playground deep links:** console opens approval tickets directly via `?ticket=<id>&status=all` and exposes the Audit checkpoint download card; playground supports `?lang=&theme=&scenario=&tamper=1` and shows the chain failure inline when tampered.
- **Tests:** `tests/test_rate_limit_redis.py`, `tests/test_audit_checkpoint.py`, `tests/test_webhook_deliveries.py`, `tests/test_sdk_full.py`, `tests/test_postgres_integration.py` and the expanded browser smoke script `scripts/browser_smoke.py`.

### Changed

- Version bumped to `2.0.0` in `pyproject.toml`, `src/compliance_harness/__init__.py`, `CITATION.cff` and the Helm chart (`version` and `appVersion`); `docs/openapi.json` regenerated with the new endpoints.
- CLI configures structured logging to **stderr** so `--json` command output on stdout stays machine-parseable; `AIH_LOG_LEVEL` controls verbosity. `cli.py` sets WARNING by default.
- Playground PII placeholders now render as `<EMAIL_1>`, `<IBAN_1>` and `<PHONE_1>`.
- Documentation updated for Redis rate limiting, audit checkpoint cadence, webhook delivery operations, full SDK usage and the v2.0.0 Cosign example.

## [1.3.0]

### Added

- **Executive Scorecard in `/console/`:** new landing view with zero-dependency inline SVG charts driven only by real endpoints (`/api/v1/health`, `/api/v1/audit/verify`, `/api/v1/approvals`, `/metrics`, `/api/v1/reports/inventory`): Art. 5 blocks, pending and decided approvals, PII redactions, RAG gate blocks, audit event count, risk-tier distribution bars, Art. 14 approval donut and RAG verdict bars, live audit-chain status pill, 5-adapter health matrix with `installed` / `missing` and fail mode, and one-click quick actions (Run sample scenario, Verify audit chain, Download evidence bundle, Export RoPA GDPR Art. 30). Responsive desktop/mobile with light/dark themes and deep links (`?lang=&theme=&tab=&sample=&verify=`).
- **Full five-language console:** natural Italian and Spanish translations added alongside DE/EN/FR (202 keys per locale, 100% key equality test with no empty or untranslated values).
- **Zero-backend Interactive Compliance Demo:** `docs/playground.md` and self-contained `docs/assets/playground.html` + `playground.css` + `playground.js` with five realistic EU AI Act scenarios (banking credit scoring, HR CV screening, healthcare triage, prohibited social scoring, SaaS chatbot with email/IBAN/phone PII), deterministic Art. 5 / Annex III / Art. 50 classification, original/redacted/restored PII diff, pure-JavaScript SHA-256 hash-chained audit trail with Verify, Tamper entry #1 and Reset controls, EN/DE/FR/IT/ES, light/dark, zero external resources or tracking.
- **Real visual assets:** high-DPI PNG screenshots captured from `ai-harness demo` with headless Google Chrome (`console-overview-light.png`, `console-overview-dark.png`, `console-simulator.png`, `console-audit.png`), a vector `architecture.svg` and a 1280×640 `social-preview.svg`; embedded in README and docs.
- **OpenAPI export:** `docs/openapi.json` generated from the live FastAPI app, with a pytest drift check (`tests/test_openapi_export.py`).
- **TypeScript client:** dependency-free `clients/typescript/client.ts` and `clients/typescript/README.md` covering chat completions, policy simulation, approvals (list, approve, reject) and audit verification.
- **Rule Plugin SDK:** `src/compliance_harness/plugins.py` with `PluginRuleMatch`, `RulePlugin` protocol, `RulePluginRegistry`, entry-point discovery (`compliance_harness.rules`) and defensive isolation of plugin exceptions and malformed matches. Integrated with `RiskClassifier`, `TenantPolicyRegistry`, `build_container` and CLI inspection without changing YAML policy behavior; documented in `docs/policy-as-code.md` and covered by `tests/test_plugins.py`.
- **Tests:** `tests/test_plugins.py`, `tests/test_openapi_export.py`, `tests/test_playground_assets.py` (including Node.js syntax and SHA-256/classification/PII behavior checks) and expanded `tests/test_console.py` for the 5-locale parity and Executive Scorecard.

### Changed

- README suite (EN/DE/FR/IT/ES), `docs/index.md`, `docs/sdk-and-cli.md`, `docs/policy-as-code.md`, `llms.txt`, `CITATION.cff` and MkDocs navigation updated for v1.3.0 and the Interactive Demo page.
- Version bumped to `1.3.0` in `pyproject.toml`, `src/compliance_harness/__init__.py`, `CITATION.cff` and the Helm chart (`version` and `appVersion`).
- CI now runs `node --check` for the console and demo JavaScript assets.

## [1.2.0]

### Added

- **One-command demo mode:** `ai-harness demo` starts the real gateway with a deterministic in-process mock upstream, preloads sample EU AI Act data (Art. 5 block, Art. 50 synthetic disclosure, PII redaction, RAG grounding verdict and approved/pending/rejected Art. 14 tickets) and serves `/console/` with zero API keys, zero Docker and no external network calls. Each start resets the demo state.
- **Industry policy pack library (`policies/`):** five validated `PolicyBundle` files — `banking-eu.yaml`, `hr-recruitment-eu.yaml`, `healthcare-eu.yaml`, `saas-support-eu.yaml` and `minimal-gdpr.yaml` — each checked by `ai-harness policy validate` in CI and pytest, with a quick selector in `policies/README.md`.
- **Framework integration examples (`examples/`):** `openai_sdk.py`, `langchain_example.py`, `crewai_or_agents.py` and `litellm_config.yaml`, syntax-checked in pytest.
- **Built-in MCP server:** `ai-harness mcp-serve` exposes a stdlib JSON-RPC 2.0 stdio server with three tools: `classify_eu_ai_act`, `simulate_policy` (dry run with redacted PII preview) and `verify_audit_chain`. No mandatory extra dependency; tool responses never echo raw prompts or PII.
- **Signed alert webhooks:** optional `webhooks:` config section delivers `art5.blocked`, `hitl.pending` and `audit.tamper_detected` events asynchronously with `X-Harness-Signature` (HMAC-SHA256 over timestamp and body), `X-Harness-Timestamp`, timeouts, bounded retries and metadata-only payloads (no prompts or PII).
- **GDPR Art. 30 RoPA export:** `GET /api/v1/reports/ropa` (tenant scoped) and `ai-harness report ropa --out <path>`, plus `ropa_article30.json` inside the signed compliance evidence pack.
- **Keyless container image signing:** the release workflow signs the GHCR image digest with Sigstore Cosign (`id-token: write` scoped to the container job). Verification command documented in `README.md` and `docs/security-and-rbac.md`.
- **Visual and adoption polish:** `docs/assets/banner.svg` hero banner embedded in the README and docs home, a "Who is this for?" table, and PyPI-first Quickstart install lines across all five READMEs.
- **Tests:** `tests/test_demo.py`, `tests/test_policy_packs.py`, `tests/test_examples.py`, `tests/test_mcp_server.py`, `tests/test_webhooks.py` and `tests/test_ropa.py`.

## [1.1.0]

### Added

- **Interactive playground (`hf_space/`):** self-contained Gradio app ready for a Hugging Face Space with zero LLM and zero API key: deterministic EU AI Act classifier with five preloaded European scenarios, live PII redaction preview (real `llm-pii-shield` or honest fallback status), policy simulation and a SHA-256 hash-chained audit trail with Verify, Tamper entry #2 and Reset controls. Core handlers are covered by `tests/test_hf_space.py`.
- **Console sample scenarios:** the Policy Simulator tab can load realistic EU AI Act scenarios in one click (prohibited social scoring, recruitment screening, banking credit scoring, customer chatbot with PII, synthetic content). DE/EN/FR translation-key parity is preserved.
- **European README suite:** `README.de.md`, `README.fr.md`, `README.it.md`, `README.es.md` plus a language switcher bar in every README, with accurate v1.1.0 features, ecosystem packages, benchmark numbers and limitations.
- **Documentation site deployment:** `.github/workflows/docs.yml` builds MkDocs in strict mode and deploys GitHub Pages; new `docs` extra (`mkdocs-material`, `pymdown-extensions`).
- **Repository governance:** `llms.txt`, `CITATION.cff`, bug report and feature request issue forms, pull request template, and monthly Dependabot updates for pip and GitHub Actions.
- **Tests:** `tests/test_hf_space.py` and `tests/test_docs_links.py` (relative links across all READMEs and `docs/`, language switcher and benchmark consistency), plus security regression tests for revoked keys, constant-time key comparison, audit error sanitization, bundle path traversal/unlisted files and mid-stream cancellation.

### Security

- Unknown, malformed or revoked API keys presented on protected routes are now rejected with HTTP 401 even when `auth.mode` is `disabled`; they no longer fall back to the implicit default-tenant admin principal.
- API key verification compares stored digests with `hmac.compare_digest` after the indexed lookup.
- Evidence bundle verification now fails closed on unlisted files, duplicate archive entries, oversized archives and unsafe member paths (absolute, drive letter, backslash, NUL, `.` / `..`) in both the archive and the manifest.
- Audit write failures return a generic error detail and log only the exception type, so raw database error text cannot leak bound parameters or stored content.

### Changed

- Pytest runs with zero warnings: explicit asyncio fixture loop scope, Alembic `path_separator = os`, and a scoped filter for the upstream FastAPI TestClient httpx deprecation in the synchronous SDK test.
- Documentation corrections: accurate role capability matrix, security header and middleware order descriptions, GitHub Container Registry package visibility note in `docs/deployment.md`, and the Python SDK quickstart now uses the synchronous context manager.

## [1.0.0]

### Added

- **Signed compliance evidence pack:** `GET /api/v1/reports/bundle` (tenant scoped ZIP) and CLI `ai-harness report bundle` / `ai-harness report verify-bundle`. The pack contains a manifest with policy hash, file checksums and optional HMAC-SHA256 signature, an Annex IV technical documentation draft, the Art. 49 register, the audit chain with verification proof, a CycloneDX CBOM (or an honest unavailability note), a FRIA checklist template and a disclaimer.
- **Web Console v1.0:** API key sign-in with role and tenant display, interactive Policy Simulator tab, approval queue filters, detail drawer and approve/reject with rationale, Audit & Evidence tab with chain verification, live metrics snapshot and one-click evidence pack download. DE/EN/FR parity is tested.
- **Kubernetes Helm chart:** `charts/enterprise-ai-compliance-harness/` with Deployment, Service, optional Ingress, HPA and Secret, PodDisruptionBudget, ConfigMap, ServiceAccount, non-root read-only security context and liveness/readiness probes.
- **Release workflow:** `.github/workflows/release.yml` runs verification, builds sdist/wheel, generates an SPDX SBOM, attaches artifacts to the GitHub release and publishes the container image to GHCR with provenance and SBOM.
- **Benchmarks:** `benchmarks/run_gateway_bench.py` and documented local results in `docs/benchmarks.md`.
- **End-to-end suite:** `tests/test_e2e_v1.py` covering key creation, tenant isolation, simulation, non-streaming and streaming chat, HITL approve/reject, tool governance, audit tamper detection and evidence pack verification.
- **Documentation:** `docs/architecture.md`, `docs/eu-ai-act-mapping.md`, `docs/security-and-rbac.md`, `docs/policy-as-code.md`, `docs/deployment.md`, `docs/sdk-and-cli.md`, `docs/benchmarks.md`, `docs/runbook.md`, `mkdocs.yml`, `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, rewritten `README.md`.
- `GET /api/v1/auth/me` identity endpoint; `/api/v1/health` now reports `policy_version`, `auth_mode` and `rate_limit_enabled`.

### Changed

- CI validates YAML manifests, policy bundles and Helm chart lint/render in addition to lint, type checks and tests.
- Approval ticket responses include `tenant_id`.

## [0.4.0]

### Added

- **Authentication, RBAC and multi-tenancy:** hashed API keys (`aih_` prefix, SHA-256 storage, prefix shown for identification) with `admin`, `reviewer`, `auditor` and `client` roles; `auth.mode: disabled | required`; tenant scoping for audit events, approvals, tool evaluations and reports.
- **Rate limiting and security headers:** tenant-keyed token-bucket limiter with `Retry-After`, security headers, request IDs and strict CORS configuration.
- **Policy as code:** versioned `PolicyBundle` envelope, Pydantic validation, keyword and regex rule hooks, tenant overrides, Art. 6(3) documented exception records; CLI `ai-harness policy validate | diff | hash`; dry-run simulator `POST /api/v1/policy/simulate`.
- **Streaming:** `stream: true` Server-Sent Events on `POST /api/v1/chat/completions` with pre-stream Art. 5/Art. 14 gates, PII restoration across split chunks, localized disclosure marker and completed audit records for success, error and aborted streams.
- **Database migrations:** Alembic (`alembic.ini`, `migrations/`) for SQLite and PostgreSQL 16 with indexes for `tenant_id`, `created_at`, `risk_tier`, approval status and chain sequence.
- **Observability:** Prometheus `GET /metrics` with request, risk, Art. 5 block, HITL, PII, RAG, upstream latency, auth and rate-limit metrics without prompts or PII in labels.
- **CLI API key management:** `ai-harness keys create | list | revoke`.
- Tests for RBAC, tenant isolation, rate limiting, policy bundles/simulator, streaming, migrations, metrics and security.

## [0.3.0]

### Added

- European Web Console at `/console` with DE/EN/FR locales, light/dark mode, overview, purpose register, approval queue and reports views wired to live endpoints.
- Human approval API (`/api/v1/approvals`, approve/reject with reviewer and rationale) and the `agent-approval` bridge.
- Report endpoints: Annex IV-style inventory, hash-only audit export and CycloneDX CBOM.
- `ai-harness report inventory | audit-export | cbom` CLI commands.
- Localized transparency disclosures, streaming-compatible PII restoration service, and additional adapter fail-mode handling.
- Docker Compose stack with PostgreSQL 16, OpenTelemetry Collector and Jaeger; multi-stage Dockerfile.

## [0.2.0]

### Added

- Tool-call governance endpoint `POST /api/v1/tools/evaluate` returning `ALLOW`, `BLOCK` or `REQUIRE_APPROVAL` with argument redaction and audit events.
- RAG grounding gate with citation and prompt-injection checks (`rag-grounding-gate` adapter).
- Migration-aware purpose register (`/api/v1/register/purposes`, `ai-harness export-register`) with Art. 6(3) exception records.
- Hash-chained audit trail with optional HMAC signatures, verification CLI and `/api/v1/audit/verify`.
- Structured JSON logging and OpenTelemetry tracing; initial Web Console and Python SDK (`ComplianceGateway`).
- Tests for tools, register, audit chain, PII adapters and gateway behavior.

## [0.1.0]

### Added

- Initial OpenAI-compatible compliance gateway: `POST /api/v1/chat/completions` with deterministic Art. 5 prohibited-practice blocking, Annex III high-risk routing through human approval, and Art. 50 transparency disclosures.
- Reversible PII redaction and restoration via `llm-pii-shield`.
- SQLite persistence with async SQLAlchemy, hash-only audit events, localized error and compliance messages in German, English and French.
- Policy configuration in `config.yaml` with SHA-256 policy hash, Typer CLI (`ai-harness serve | check-config | inspect | audit verify`).
- Multi-stage Dockerfile, Docker Compose, and continuous integration with lint, type checks and tests.
