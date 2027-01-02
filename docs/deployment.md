# Deployment

## Local installation

Requires Python 3.12+.

```bash
pip install "enterprise-ai-compliance-harness[all]"

# Optional: zero-key offline demo (mock upstream, sample EU AI Act data, console at /console/)
ai-harness demo

# Production gateway with an OpenAI-compatible upstream
export OPENAI_API_KEY=sk-... UPSTREAM_BASE_URL=https://api.openai.com/v1
ai-harness --config config.yaml check-config
ai-harness --config config.yaml serve
```

Source contribution uses the editable install described in `CONTRIBUTING.md`.

### Local risk-alert webhooks and RoPA

Set `webhooks.enabled: true` with `webhooks.urls` and `AIH_WEBHOOK_SIGNING_KEY` to deliver signed `art5.blocked`, `hitl.pending` and `audit.tamper_detected` alerts (see `docs/security-and-rbac.md`). Export a tenant-scoped GDPR Art. 30 RoPA with `ai-harness report ropa --out ropa.json --tenant <tenant>` or `GET /api/v1/reports/ropa`.

The service listens on `127.0.0.1:8080` by default. Open `http://127.0.0.1:8080/console/` for the Web Console and `http://127.0.0.1:8080/api/v1/health` for health.

For production, create API keys and enable authentication:

```bash
export AIH_AUTH__MODE=required
export AIH_AUDIT_SIGNING_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
.venv/bin/ai-harness keys create --tenant default --role admin --name bootstrap
```

The raw key is printed once. Set `AIH_SERVICE__DATABASE_URL` to a PostgreSQL DSN when not using SQLite.

## Database migrations

Alembic manages the schema for SQLite and PostgreSQL. On a fresh database run:

```bash
AIH_SERVICE__DATABASE_URL=sqlite+aiosqlite:///./data/harness.db .venv/bin/alembic upgrade head
```

The container entrypoint runs `alembic upgrade head` before starting the server.

## Docker Compose (app + PostgreSQL 16 + OpenTelemetry + Jaeger)

`docker-compose.yml` defines the harness, PostgreSQL 16, an OpenTelemetry Collector and Jaeger. Prepare `.env` (copy `.env.example`), set `OPENAI_API_KEY`, `UPSTREAM_BASE_URL`, `AIH_AUTH__MODE=required` and the database credentials, then:

```bash
docker compose up --build
```

Create the first admin key inside the app container:

```bash
docker compose exec app ai-harness --config /app/config.yaml keys create --tenant default --role admin --name bootstrap
```

Endpoints: harness `http://127.0.0.1:8080`, Jaeger UI `http://127.0.0.1:16686`.

> The repository CI validates `docker-compose.yml` as YAML and exercises the application natively; Docker image builds run in the `release.yml` workflow on version tags.

## Kubernetes (Helm)

Chart: `charts/enterprise-ai-compliance-harness/`. It creates a Deployment (2 replicas by default), Service, ServiceAccount, ConfigMap with `config.yaml`, optional Secret, optional Ingress, optional HPA, and a PodDisruptionBudget. The pod runs as UID/GID 10001 with `readOnlyRootFilesystem: true`, all capabilities dropped, and `/app/data` plus `/tmp` as writable volumes. Liveness and readiness probes call `/api/v1/health`.

```bash
helm lint charts/enterprise-ai-compliance-harness
helm template compliance charts/enterprise-ai-compliance-harness > /dev/null
helm upgrade --install compliance charts/enterprise-ai-compliance-harness \
  --namespace compliance --create-namespace \
  --set ingress.enabled=true \
  --set ingress.hosts[0].host=harness.example.com \
  --set secret.existingSecret=harness-secrets
```

Provide secrets via an existing Kubernetes Secret (`secret.existingSecret`) containing at least `OPENAI_API_KEY`, `AIH_AUDIT_SIGNING_KEY` and any database credentials. Override `config.policy` with your policy file (or mount your own ConfigMap). Create a bootstrap key after rollout:

```bash
kubectl exec -n compliance deploy/compliance-enterprise-ai-compliance-harness -- \
  ai-harness --config /app/config.yaml keys create --tenant default --role admin --name bootstrap
```

For PostgreSQL in Kubernetes, set `AIH_SERVICE__DATABASE_URL` in `env` (or the Secret) and run the migration job or let the first pod run `alembic upgrade head` before serving. The container command already migrates before `serve`.

## Container image (GHCR)

The release workflow publishes `ghcr.io/miladsaraf/enterprise-ai-compliance-harness` (tags include the semantic version, `major.minor`, `sha` and `latest`) with provenance, an SBOM and a keyless Sigstore Cosign signature. Verify a release before pulling:

```bash
cosign verify ghcr.io/miladsaraf/enterprise-ai-compliance-harness:v1.2.0 \
  --certificate-identity-regexp '^https://github\.com/miladsaraf/enterprise-ai-compliance-harness/\.github/workflows/release\.yml@refs/tags/v.*$' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

> **Operator note:** The GHCR package inherits private visibility by default in some repositories. If you distribute public container images, open the package settings on GitHub (Packages → `enterprise-ai-compliance-harness` → Package settings → Change visibility) and set the package visibility to **Public**. For private packages, authenticate first with a personal access token that has `read:packages`:
>
> ```bash
> echo "$GHCR_TOKEN" | docker login ghcr.io -u <github-user> --password-stdin
> docker pull ghcr.io/miladsaraf/enterprise-ai-compliance-harness:1.2.0
> ```

## Observability

- `GET /metrics` exposes Prometheus text metrics (request counts and durations, risk tiers, Art. 5 blocks, HITL queue depth and approval latency, PII redactions, RAG verdicts, upstream latency, auth and rate-limit rejections). Labels never contain prompts, PII or tenant IDs.
- OpenTelemetry traces export to the Collector in Compose (`OTEL_EXPORTER_OTLP_ENDPOINT`); Jaeger shows end-to-end spans.
- Logs are structured JSON with request IDs.

## Version pinning and release artifacts

Version tags (`v*`) trigger `.github/workflows/release.yml`: it runs lint, type checks and tests, builds the sdist and wheel, writes an SPDX SBOM, attaches artifacts to the GitHub release, builds/pushes the container image to `ghcr.io/miladsaraf/enterprise-ai-compliance-harness` with provenance and SBOM attestations, and signs the image digest keyless with Sigstore Cosign. The `publish.yml` workflow publishes the release to PyPI through trusted publishing.

## Not executed locally

The Docker CLI was not available on the development machine, so `docker build` and `docker compose up` were not run locally. YAML manifests, the Helm chart and workflows were validated locally (`helm lint`, `helm template`, YAML parsing) and container builds run in CI.
