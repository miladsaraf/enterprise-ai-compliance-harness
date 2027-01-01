# Security and RBAC

## Authentication modes

`auth.mode` controls API key authentication:

| Mode | Behavior |
| --- | --- |
| `disabled` (default) | No key required. Every caller is treated as `Principal(tenant_id="default", role="admin")`. Keeps local development and existing integrations zero-friction. |
| `required` | Every endpoint except `GET /api/v1/health` requires a valid API key in `auth.header_name` (default `x-api-key`). Missing or revoked keys return HTTP 401. Recommended for any shared or production deployment. |

API keys are created with `ai-harness keys create --tenant <tenant> --role <role> --name <label>`. The raw key (`aih_<token>`) is printed once; only its SHA-256 hash and the first 12 characters (prefix for identification) are stored. Keys can be listed (`ai-harness keys list`) and revoked (`ai-harness keys revoke <key_id>`); revocation is effective immediately.

## Roles and capabilities

| Capability | `admin` | `reviewer` | `auditor` | `client` |
| --- | --- | --- | --- | --- |
| Chat completions, tool evaluation | yes | yes | yes | yes |
| Policy simulation, purpose register | yes | yes | yes | yes |
| `GET /api/v1/auth/me` | yes | yes | yes | yes |
| List/get approvals | yes | yes | yes | no |
| Decide approvals (approve/reject) | yes | yes | no | no |
| Reports (inventory, audit export, CBOM, evidence bundle) | yes | yes | yes | no |
| Audit verification | yes | yes | yes | yes |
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

Token-bucket rate limiting is enabled by `rate_limit.enabled`. Limits are keyed by the resolved principal tenant (even when auth is disabled, so the implicit tenant is limited), with `requests_per_minute` and `burst`. `/api/v1/health` and `/metrics` are exempt from rate limiting; `health` is also exempt from authentication. Exceeded limits return HTTP 429 with `Retry-After` and a localized error body. The default backend is in-memory (`TokenBucketRateLimiter`); the interface is small so a Redis-backed implementation can be added without changing middleware.

## Security headers and middleware

Middleware order (outermost first): Request ID, Security Middleware (headers, principal resolution, rate limit), CORS.

Security headers set on responses:

- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: no-referrer`
- `Permissions-Policy: camera=(), microphone=(), geolocation=()`

CORS is restricted to `service.cors_origins` (empty list by default; the console is served same-origin).

Request IDs (`X-Request-ID`) are propagated to logs, audit records and responses for correlation.

## Audit integrity

Audit events are appended to a SHA-256 hash chain (`event_hash = SHA256(prev_hash + canonical event fields)`). With `audit.signing_key` (or `AIH_AUDIT_SIGNING_KEY`) set, events also carry an HMAC-SHA256 signature. Verification (`GET /api/v1/audit/verify`, `ai-harness audit verify`, `ai-harness report verify-bundle`) recomputes the chain and identifies the first broken sequence number. Any direct row edit, deletion or reordering is detected.

Defaults that limit data exposure:

- `audit.store_content: false` keeps only hashes of prompts and responses, never raw text or PII.
- Prometheus metric labels never include tenant IDs, prompts or PII.
- Evidence packs include the disclaimer and are tenant scoped.

## Hardening checklist

1. Set `auth.mode: required` and create bootstrap admin keys with `ai-harness keys create`.
2. Set `audit.signing_key` (or `AIH_AUDIT_SIGNING_KEY`) to a strong random secret and store it outside the config file.
3. Use PostgreSQL with TLS in production; do not expose SQLite files on shared storage.
4. Terminate TLS at the Ingress or reverse proxy; keep the service ClusterIP.
5. Run the container as non-root with a read-only root filesystem (the Helm chart enforces both).
6. Restrict `/metrics` at the network layer or scrape with an admin/auditor/reviewer key.
7. Rotate keys periodically (`keys revoke` + `keys create`) and review `keys list`.
8. Keep `rate_limit.enabled: true` and tune limits per tenant.
