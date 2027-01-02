# Runbook

Operational procedures for the compliance harness.

## Health checks

- Readiness/liveness: `GET /api/v1/health` returns 200 with `status`, `version`, adapter availability, `policy_version`, `auth_mode` and `rate_limit_enabled`.
- Kubernetes probes call this endpoint; the container exposes port 8080.
- Check the active policy hash after each rollout: it must match `ai-harness policy hash <file>`.

## Backup

State lives in the database and, when enabled, local adapter directories:

- **SQLite:** copy `data/harness.db` (and `data/approvals/` if `hitl` uses the filesystem bridge). Stop the service or use `sqlite3 .backup` for a consistent snapshot. Test restores regularly.
- **PostgreSQL:** use `pg_dump --format=custom` on a schedule, store encrypted off-host, and verify restores into a scratch database.
- **Secrets and policy:** keep `config.yaml`, API key hashes (in the DB), `AIH_AUDIT_SIGNING_KEY` and upstream credentials in a secret manager with the same backup/retention policy as the database.
- **Evidence packs:** exported bundles are self-contained and signed; archive them in immutable storage for retention (for example WORM buckets) because they are the long-term evidence artifact.

## API key rotation

1. Create a new key with the same tenant and role: `ai-harness keys create --tenant acme --role admin --name admin-2027q2`.
2. Deploy the new key to the caller and verify `GET /api/v1/auth/me` shows the new prefix and tenant.
3. Revoke the old key: `ai-harness keys revoke <key_id>`.
4. Confirm the old key now returns 401 and that audit/approval flows continue.
5. Record the rotation in change management; the `api_keys` table keeps the creation/revocation timestamps.

For the audit signing key (`AIH_AUDIT_SIGNING_KEY`), rotating the HMAC key affects signature verification of historical events and evidence packs. Keep old keys available for verification of archived bundles, or verify archived bundles before rotating; new events are signed with the new key. Always re-verify the chain after rotation (`ai-harness audit verify`) and export a fresh evidence pack.

## Audit verification

```bash
ai-harness --config config.yaml audit verify
curl -s -H "x-api-key: $KEY" http://127.0.0.1:8080/api/v1/audit/verify | jq
curl -s -H "x-api-key: $KEY" http://127.0.0.1:8080/api/v1/audit/checkpoint | jq
ai-harness --config config.yaml audit checkpoint --out checkpoint.json
ai-harness --config config.yaml audit verify-checkpoint checkpoint.json
ai-harness --config config.yaml audit verify-checkpoint checkpoint.json --bundle evidence.zip
ai-harness report verify-bundle evidence.zip --json
```

- **Valid chain:** `valid: true`, `event_count`, `head_hash`.
- **Broken chain:** `valid: false` with `broken_at_seq`. Treat this as a security incident: preserve the database file and logs, do not edit rows to "fix" the chain, and compare against external backups or exported audit slices.
- **Checkpoint verification:** `verify-checkpoint` reports `checkpoint: valid` when the live database or evidence bundle still contains the anchored head and has the same or a greater length. It reports truncation or full replacement when the observed chain is shorter or has a different head at the same length. Set `AIH_AUDIT_SIGNING_KEY` (or pass `--signing-key`) to verify the checkpoint signature; an unsigned checkpoint shows `signature: not_present`.

## Audit checkpoint anchoring

Hash chaining alone cannot detect an administrator who replaces the entire database with a shorter, internally valid chain. Anchor the chain head outside the database:

1. **Cadence:** export a checkpoint at least once per retention interval. Recommended: hourly for active production audit streams, daily at minimum before backup rotation, and always immediately before a migration, signing-key rotation, restore or schema change.
2. **Export:** `ai-harness --config config.yaml audit checkpoint --out checkpoint.json` (or `GET /api/v1/audit/checkpoint`). The file contains `seq`, `head_hash`, `event_count`, `timestamp`, `policy_sha256` and, with `AIH_AUDIT_SIGNING_KEY` set, an HMAC-SHA256 signature.
3. **Anchor:** write the file to storage the database administrator cannot rewrite: an object store bucket with Object Lock / compliance mode, an external WORM system, or a committed and signed git tag in a protected repository. Never store the only copy on the database host.
4. **Verify:** after every restore, failover or migration run `ai-harness audit verify-checkpoint checkpoint.json` (or `--bundle evidence.zip` to check a bundle). `checkpoint: invalid` with a truncation or head-mismatch reason is a security incident: preserve logs and snapshots and follow the incident-response steps below.
5. **Signing key separation:** keep `AIH_AUDIT_SIGNING_KEY` in a secret manager separate from database credentials and from the checkpoint archive.

## Webhook delivery log and retries

When alert webhooks are enabled, every delivery attempt is persisted in `webhook_deliveries` (event, URL, status `pending` / `delivered` / `dead_letter`, HTTP status code, attempt count and metadata-only payload).

- List deliveries: `ai-harness --config config.yaml webhooks list` (filters: `--status`, `--tenant`, `--limit`; add `--json` for machine output) or `GET /api/v1/webhooks/deliveries` with an admin or auditor key.
- Retry failures: fix the receiver, then run `ai-harness --config config.yaml webhooks retry-failed` to re-sign and re-send dead-lettered payloads. Retries reuse the stored metadata-only payload; they never read prompts or PII.
- Monitor `aih_webhook_deliveries_total{event,outcome}` in Prometheus (`delivered`, `failed`, `retry`, `retried`, `dead_letter`). Persistent `dead_letter` growth means the receiver is down, rejecting signatures or timing out.

## Evidence pack generation

1. Ensure the audit chain verifies.
2. Export a bundle as an admin/auditor/reviewer of the tenant: Console **Audit & Evidence → Download evidence pack**, `GET /api/v1/reports/bundle`, or `ai-harness report bundle --out evidence.zip`.
3. Verify it offline: `ai-harness report verify-bundle evidence.zip` with the signing key available.
4. Check `manifest.json`: `policy_version`, file checksums, signature status and `audit.valid` must be as expected.
5. Archive with retention metadata. The pack includes `DISCLAIMER.md`; it is technical evidence, not a legal opinion or certification.

## Incident response

1. **Triage and contain.** Capture alert details, request IDs, tenant IDs and timestamps. If a key is compromised, revoke it immediately (`keys revoke`). If the upstream is compromised or leaking data, switch `adapters.*.fail_mode` to `closed` and rotate upstream credentials.
2. **Prohibited-practice or gate bypass suspicion.** Verify audit integrity (`audit verify`), inspect `/metrics` for `art5_block` and gate counters, and review structured logs. The deterministic controls run before model calls; confirm policy version and configuration.
3. **Rate-limit or availability incident.** Check 429 counters, per-tenant limits and upstream latency metrics; scale replicas/HPA and adjust `rate_limit` values per tenant.
4. **Human-approval incident.** Inspect the ticket via `/api/v1/approvals/{id}` and audit events (`APPROVED`/`REJECTED`) to confirm reviewer identity and rationale. Never decide tickets on behalf of a reviewer.
5. **Data protection incident (PII exposure).** Redaction runs before inference; if an issue is suspected, verify adapter health, the `fail_mode` and PII redaction metrics. Audit records store hashes only by default (`store_content: false`), which limits exposure. Follow your GDPR Art. 33/34 notification timelines and legal guidance.
6. **Evidence preservation.** Before changes, snapshot the database, export audit slices (`/api/v1/audit/export`) and build an evidence pack. Record all actions with timestamps and operators.
7. **Post-incident.** Root-cause the issue, update policy/rules or runbooks, add a regression test, and disclose to affected parties as required by law and contract.

## Common operational tasks

| Task | Command |
| --- | --- |
| Validate config after edit | `ai-harness policy validate config.yaml` |
| Compare policy versions | `ai-harness policy diff old.yaml new.yaml` |
| Dry-run a prompt | `POST /api/v1/policy/simulate` or Console **Policy Simulator** |
| Create reviewer key | `ai-harness keys create --tenant acme --role reviewer --name dpo` |
| Backup SQLite | `sqlite3 data/harness.db ".backup 'backup.db'"` |
| Backup PostgreSQL | `pg_dump --format=custom -f harness.dump "$DATABASE_URL"` |
| Check migrations | `alembic current`, `alembic upgrade head` |
| Export audit checkpoint | `ai-harness audit checkpoint --out checkpoint.json` |
| Verify archived checkpoint | `ai-harness audit verify-checkpoint checkpoint.json` |
| List webhook deliveries | `ai-harness webhooks list --status dead_letter` |
| Retry failed webhooks | `ai-harness webhooks retry-failed` |
