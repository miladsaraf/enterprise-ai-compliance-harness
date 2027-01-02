# Security and RBAC

## Authentication modes

`auth.mode` controls API key authentication:

| Mode | Behavior |
| --- | --- |
| `disabled` (default) | No key required. Requests without a key are treated as `Principal(tenant_id="default", role="admin")`. A key that is explicitly presented on a protected route but is unknown, malformed or revoked is rejected with HTTP 401; it never falls back to the implicit admin. Keeps local development and existing integrations zero-friction. |
| `required` | Every endpoint except `GET /api/v1/health` requires a valid API key in `auth.header_name` (default `x-api-key`). Missing, invalid or revoked keys return HTTP 401. Recommended for any shared or production deployment. |

API keys are created with `ai-harness keys create --tenant <tenant> --role <role> --name <label>`. The raw key (`aih_<token>`) is printed once; only its SHA-256 hash and the first 12 characters (prefix for identification) are stored. Keys can be listed (`ai-harness keys list`) and revoked (`ai-harness keys revoke <key_id>`); revocation is effective immediately.

## Roles and capabilities

| Capability | `admin` | `reviewer` | `auditor` | `client` |
| --- | --- | --- | --- | --- |
| Chat completions, tool evaluation | yes | no | no | yes |
| Policy simulation | yes | yes | yes | yes |
| Purpose register, `GET /api/v1/auth/me` | yes | yes | yes | yes |
| List/get approvals | yes | yes | yes | no |
| Decide approvals (approve/reject) | yes | yes | no | no |
| Reports (inventory, audit export, CBOM, evidence bundle) | yes | yes | yes | no |
| Audit verification and checkpoints | yes | yes | yes | no |
| Webhook delivery log (`GET /api/v1/webhooks/deliveries`) | yes | no | yes | no |
| `GET /metrics` | yes | yes | yes | no |

Implementations return HTTP 403 for an authenticated principal without the required capability. Cross-tenant access to approval tickets or evidence returns 404 (ticket lookup is tenant scoped) or excludes foreign rows (reports and lists).

## Tenant isolation

Every API key carries a `tenant_id` (default `default`). The resolved tenant scopes:

- audit events written and exported,
- approval tickets (list, get, approve, reject),
- tool evaluations and their tickets,
- reports, audit exports, CBOM and the evidence bundle.

A principal from tenant `globex` cannot read, decide or export data that belongs to tenant `acme`. Tenant policy overrides are loaded through `PolicyBundle` / `TenantPolicyRegistry`.

## Rate limiting

Token-bucket rate limiting is enabled by `rate_limit.enabled`. Limits are keyed by the resolved principal tenant (even when auth is disabled, so the implicit tenant is limited), with `requests_per_minute` and `burst`. `/api/v1/health` and `/metrics` are exempt from rate limiting; `health` is also exempt from authentication. Exceeded limits return HTTP 429 with `Retry-After` and a localized error body.

Two backends share the same `consume()` interface:

| Backend | Config | Behavior |
| --- | --- | --- |
| `memory` (default) | `rate_limit.backend: memory` | Per-process token bucket (`TokenBucketRateLimiter`). Zero setup; suitable for a single replica. |
| `redis` | `rate_limit.backend: redis`, `rate_limit.redis_url: redis://host:6379/0` | Shared token bucket (`RedisTokenBucketRateLimiter`) executed as one atomic Lua script using Redis `TIME`, so all replicas enforce a single tenant quota. Keys use `redis_key_prefix` (default `aih:ratelimit:`) and operations honor `redis_timeout_seconds`. |

Install the optional dependency with `pip install "enterprise-ai-compliance-harness[redis]"`. If the Redis package is missing when `backend: redis` is configured, startup fails with a clear configuration error.

## Security headers and middleware

Middleware order (outermost first): Request ID, CORS, Security Middleware (headers, principal resolution, rate limit).

Security headers set on responses:

- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy: camera=(), microphone=(), geolocation=()`
- `Cross-Origin-Opener-Policy: same-origin`

CORS is restricted to `service.cors_origins` (empty list by default; the console is served same-origin).

Request IDs (`X-Request-ID`) are propagated to logs, audit records and responses for correlation.

## Audit integrity

Audit events are appended to a SHA-256 hash chain (`event_hash = SHA256(prev_hash + canonical event fields)`). With `audit.signing_key` (or `AIH_AUDIT_SIGNING_KEY`) set, events also carry an HMAC-SHA256 signature. Verification (`GET /api/v1/audit/verify`, `ai-harness audit verify`, `ai-harness report verify-bundle`) recomputes the chain and identifies the first broken sequence number. Any direct row edit, deletion or reordering is detected.

### Signed audit checkpoints (external chain-head anchoring)

A hash chain proves internal consistency, but an administrator who deletes and recreates the whole database can produce a shorter, internally valid chain. Checkpoints close that gap by anchoring the chain head outside the database:

- `GET /api/v1/audit/checkpoint` returns `seq`, `head_hash`, `event_count`, `timestamp`, `policy_sha256`, `signature_mode`, `signature_algorithm` and (when `AIH_AUDIT_SIGNING_KEY` is set) an HMAC-SHA256 `signature` over the canonical checkpoint fields.
- `ai-harness audit checkpoint --out checkpoint.json` writes the same document from the CLI.
- `ai-harness audit verify-checkpoint checkpoint.json` (optionally `--bundle evidence.zip`, `--json`; set `AIH_AUDIT_SIGNING_KEY` to check the signature) compares the archived checkpoint with the live chain or evidence bundle. It reports `checkpoint: valid` when the observed chain is intact and has the same or a greater length with the anchored head still present; it reports truncation (`observed N events, checkpoint anchors M`) or replacement at the same length (`audit head mismatch`) otherwise.
- Anchor cadence: export and store a checkpoint at least once per retention interval (recommended: **hourly for production audit streams**, at minimum **daily before backup rotation**, and immediately before any migration, key rotation or schema change). Send it to an append-only destination outside the database host — object storage with Object Lock / compliance mode, an external WORM store, or a signed git tag/commit in a protected repository. Keep the signing key in a separate secret manager from the database credentials.

Defaults that limit data exposure:

- `audit.store_content: false` keeps only hashes of prompts and responses, never raw text or PII.
- Prometheus metric labels never include tenant IDs, prompts or PII.
- Evidence packs include the disclaimer and are tenant scoped. `verify-bundle` also rejects unlisted files, duplicate archive entries, oversized archives and unsafe paths (absolute paths, drive letters, backslashes, NUL bytes and `..` traversal), and validates every manifest file entry before reading it.
- API key lookup uses a SHA-256 hash index followed by a constant-time `hmac.compare_digest` check. Only the hash and a 12-character prefix are stored.
- Audit write failures return a generic error detail (`audit append failed`) without echoing raw database exception text, which could contain bound parameters or stored content.
- Mid-stream client aborts append a `stream_aborted` audit event under an asyncio shield, so the stream ends with a valid chain.

## Alert webhooks

Optional HMAC-SHA256-signed webhooks deliver compliance events without blocking the request path. Configure them in `config.yaml`:

```yaml
webhooks:
  enabled: true
  urls: ["https://alerts.example.com/harness"]
  secret_env: "AIH_WEBHOOK_SIGNING_KEY"
  timeout_seconds: 5.0
  max_retries: 2
  events: [art5.blocked, hitl.pending, audit.tamper_detected]
```

- Events: `art5.blocked` (Art. 5 prohibited request), `hitl.pending` (Art. 14 approval ticket opened) and `audit.tamper_detected` (hash-chain verification failure).
- Headers: `X-Harness-Event`, `X-Harness-Timestamp` and `X-Harness-Signature: sha256=<hex>`, where the HMAC-SHA256 is computed over `<timestamp>.<raw body>` with the secret from `AIH_WEBHOOK_SIGNING_KEY`.
- Payloads contain event metadata only (request/ticket ids, tenant, risk tier, rule ids, model). Raw prompts, responses, PII and free-text fields are removed before delivery.
- Delivery is asynchronous with a bounded timeout and bounded retries per URL; failures are logged and never block or fail the API request.
- Every attempt is persisted in `webhook_deliveries` with event, URL, status (`pending` / `delivered` / `dead_letter`), last HTTP status code, attempt count and the metadata-only payload. Inspect the tenant-scoped log with `GET /api/v1/webhooks/deliveries` (admin or auditor) or `ai-harness webhooks list --status dead_letter`; re-sign and re-send failed deliveries with `ai-harness webhooks retry-failed`. Prometheus exposes `aih_webhook_deliveries_total{event,outcome}`.

Verify a signature in Python:

```python
import hashlib
import hmac

expected = "sha256=" + hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
assert hmac.compare_digest(expected, request.headers["X-Harness-Signature"])
```

## Container image signing (keyless Cosign)

Release tags sign the published GHCR image digest with Sigstore Cosign in keyless mode (GitHub OIDC, `id-token: write` scoped to the container job). Verify an image before deploying:

```bash
cosign verify ghcr.io/miladsaraf/enterprise-ai-compliance-harness:v2.0.0 \
  --certificate-identity-regexp '^https://github\.com/miladsaraf/enterprise-ai-compliance-harness/\.github/workflows/release\.yml@refs/tags/v.*$' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

Pin deployments to the verified digest (the signature covers the digest) and keep `provenance: true` and SBOM attestations enabled.

## Hardening checklist

1. Set `auth.mode: required` and create bootstrap admin keys with `ai-harness keys create`.
2. Set `audit.signing_key` (or `AIH_AUDIT_SIGNING_KEY`) to a strong random secret and store it outside the config file.
3. Use PostgreSQL with TLS in production; do not expose SQLite files on shared storage.
4. Terminate TLS at the Ingress or reverse proxy; keep the service ClusterIP.
5. Run the container as non-root with a read-only root filesystem (the Helm chart enforces both).
6. Restrict `/metrics` at the network layer or scrape with an admin/auditor/reviewer key.
7. Rotate keys periodically (`keys revoke` + `keys create`) and review `keys list`.
8. Keep `rate_limit.enabled: true` and tune limits per tenant; use `rate_limit.backend: redis` with a shared Redis instance when running more than one replica.
9. Export signed audit checkpoints on a fixed schedule with `ai-harness audit checkpoint --out checkpoint.json` and archive them outside the database host (Object Lock / WORM / protected git). Verify restored or migrated databases with `ai-harness audit verify-checkpoint checkpoint.json`.
