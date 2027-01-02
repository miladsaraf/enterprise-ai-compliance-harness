# Architecture

The harness is a self-hosted FastAPI service that sits between internal applications and any OpenAI-compatible model endpoint. It enforces compliance controls inside the request path and writes a tamper-evident audit trail for every decision.

## Request flow

```mermaid
flowchart TD
    Client["Client application / SDK / Web Console"] --> Sec["SecurityMiddleware<br/>request ID, security headers, CORS, auth, rate limit"]
    Sec --> Router["POST /api/v1/chat/completions"]
    Router --> Locale["Locale negotiation (de / en / fr)<br/>+ purpose resolution"]
    Locale --> Classify{"Deterministic classifier<br/>Art. 5 / Annex I + III / Art. 50"}
    Classify -->|prohibited| Block["403 + audit event"]
    Classify -->|high_risk| Hitl["Art. 14 approval gate<br/>agent-approval + ticket queue"]
    Hitl -->|pending or rejected| Pending["202 / 403 + audit event"]
    Hitl -->|approved| Pii["Reversible PII redaction<br/>llm-pii-shield"]
    Classify -->|limited or minimal| Pii
    Pii --> Upstream["Upstream OpenAI-compatible model<br/>non-streaming or SSE streaming"]
    Upstream --> Restore["PII restoration<br/>placeholder-safe for split chunks"]
    Restore --> Rag{"RAG chunks present?"}
    Rag -->|yes| Gate["Grounding, citation and injection gate<br/>rag-grounding-gate"]
    Rag -->|no| Disclosure["Art. 50 disclosure metadata and headers"]
    Gate -->|blocked| RagBlock["422 + audit event"]
    Gate -->|passed| Disclosure
    Disclosure --> Audit["SHA-256 hash-chained audit record<br/>tenant scoped, optional HMAC"]
    Audit --> Response["OpenAI-compatible response<br/>+ compliance block"]
```

Key properties:

- **Deterministic controls first.** Classification, PII handling, tool decisions and transparency rules run before any model call. A prohibited prompt never reaches the upstream model.
- **Streaming is gated before bytes flow.** For `stream: true`, Art. 5, Art. 14 and RAG pre-checks happen before the `StreamingResponse` is created. The completed audit record is appended when the stream ends, errors or is aborted.
- **Tenant isolation.** Every audit event, approval ticket, API key and report query is scoped by `tenant_id` resolved from the API key (or the implicit `default` tenant when auth is disabled).
- **Evidence is verifiable and externally anchorable.** Audit records form a per-database hash chain (`seq`, `prev_hash`, `event_hash`). Signed checkpoints (`GET /api/v1/audit/checkpoint`) anchor the chain head outside the database so truncation or full replacement is detectable. An evidence pack bundles the chain, verification proof, checksums and an optional HMAC-SHA256 signature over the manifest.

## Components

```mermaid
flowchart LR
    subgraph API["FastAPI application"]
        GW["gateway.py"]
        AP["approvals.py"]
        TL["tools.py"]
        RG["register.py"]
        RP["reports.py"]
        PO["policy.py"]
        AU["audit.py"]
        AUTH["auth.py"]
        MT["metrics.py"]
    end
    subgraph Services
        ROUTER["Router<br/>pipeline orchestration"]
        PII["PiiShield"]
        HITL["ApprovalService"]
        TOOLS["ToolGovernance"]
        REPORTS["ReportService"]
        EVID["EvidenceService"]
        POL["PolicyBundle + Simulator"]
        KEYS["ApiKeyService"]
        RL["TokenBucket / Redis rate limiter"]
    end
    subgraph Adapters
        A1["llm-pii-shield"]
        A2["rag-grounding-gate"]
        A3["agent-approval"]
        A4["pqc-cbom-scan"]
        A5["llm-edge-runtime"]
    end
    subgraph Infra
        DB[("SQLite or PostgreSQL 16<br/>SQLAlchemy async + Alembic")]
        REDIS[("Optional Redis<br/>shared rate-limit store")]
        MET["Prometheus metrics"]
        OTEL["OpenTelemetry traces"]
        LOG["Structured JSON logs"]
    end
    API --> Services
    Services --> Adapters
    Services --> DB
    RL --> REDIS
    ROUTER --> MET
    GW --> OTEL
    ROUTER --> LOG
```

## Data model

| Table | Purpose | Tenant scoped |
| --- | --- | --- |
| `audit_events` | Hash-chained compliance decisions (`seq`, `event_type`, `tenant_id`, `payload`, `event_hash`) | yes |
| `approval_tickets` | Human approval queue with status, reviewer, rationale, timestamps | yes |
| `webhook_deliveries` | Persisted alert webhook attempts and retry queue (`event`, `url`, `status` pending/delivered/dead_letter, `attempts`, `last_status_code`, metadata-only `payload`) | yes |
| `api_keys` | SHA-256 hashed API keys with role, tenant, prefix and revocation | yes |
| `purposes` | Art. 49 / Art. 6(3) purpose register entries | no (policy-backed, read-only API) |

Indexes cover `tenant_id`, `created_at`, `risk_tier`, `approval_status` and chain `seq`. Alembic migrations in `migrations/` create the schema for SQLite (zero-setup default) and PostgreSQL 16.

## Policy and configuration

`config.yaml` is validated by Pydantic (`PolicyConfig`) or as a versioned `PolicyBundle` envelope (`apiVersion: compliance.miladsaraf.com/v1`, `kind: PolicyBundle`). The effective policy exposes a stable SHA-256 `policy_version` that is recorded in responses, `/api/v1/health` and evidence manifests. Environment variables with the `AIH_` prefix overlay YAML values (for example `AIH_SERVICE__DATABASE_URL`).

## Deployment modes

- **Single process, SQLite.** Default for local development and small deployments.
- **Docker Compose.** App container, PostgreSQL 16, OpenTelemetry Collector and Jaeger. The image runs `alembic upgrade head` before `ai-harness serve`.
- **Kubernetes.** Helm chart at `charts/enterprise-ai-compliance-harness/` with non-root read-only root filesystem, probes, PDB, optional HPA, Ingress and Secret references.
