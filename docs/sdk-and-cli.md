# SDK and CLI

## Python SDK

Both a synchronous client (`ComplianceGateway`) and an asynchronous client (`AsyncComplianceGateway`) are exported from `compliance_harness`. Both cover the full gateway surface: `chat`, `chat_stream` (typed SSE chunk iterator), `simulate_policy`, `list_approvals`, `get_approval`, `approve`, `reject`, `evaluate_tool`, `verify_audit`, `audit_checkpoint`, `purposes`, `health`, `inventory_report`, `ropa_report` and `download_evidence_bundle`. Errors raise `GatewayError` with the HTTP status, error code and `compliance` payload. `PolicyConfig` loads and validates local policy files in Python and computes `policy_hash`.

### Synchronous client (context manager)

```python
from compliance_harness import ComplianceGateway

with ComplianceGateway(
    base_url="http://127.0.0.1:8080",
    api_key="aih_...",  # omit when auth.mode is disabled
) as gateway:
    health = gateway.health()
    print(health["policy_version"], health["auth_mode"])

    reply = gateway.chat(
        [{"role": "user", "content": "Contact max.mustermann@example.com about invoice 42."}],
        purpose_id="customer_support",
        locale="en",
    )
    print(reply["choices"][0]["message"]["content"])
    print(reply["compliance"]["risk_level"], reply["compliance"]["disclosure"])

    for chunk in gateway.chat_stream(
        [{"role": "user", "content": "Summarise the service status."}],
        purpose_id="customer_support",
        locale="en",
    ):
        delta = chunk["choices"][0].get("delta", {}) if chunk.get("choices") else {}
        print(delta.get("content", ""), end="")

    pending = gateway.list_approvals(status="pending")
    if pending["tickets"]:
        ticket_id = pending["tickets"][0]["id"]
        gateway.approve(ticket_id, reviewer_id="dpo@acme.example", rationale="Reviewed")

    checkpoint = gateway.audit_checkpoint()
    print(checkpoint["seq"], checkpoint["head_hash"])
```

### Asynchronous client and approvals workflow

```python
import asyncio
from compliance_harness import AsyncComplianceGateway

async def main() -> None:
    async with AsyncComplianceGateway(
        base_url="http://127.0.0.1:8080",
        api_key="aih_...",
    ) as gateway:
        health = await gateway.health()
        print(health["policy_version"], health["auth_mode"])

        reply = await gateway.chat(
            "Contact max.mustermann@example.com about invoice 42.",
            purpose_id="customer_support",
            locale="en",
        )
        print(reply["compliance"]["risk_level"])

        async for chunk in gateway.chat_stream(
            [{"role": "user", "content": "Hello"}],
            purpose_id="customer_support",
            locale="en",
        ):
            choices = chunk.get("choices") or []
            if choices:
                print(choices[0].get("delta", {}).get("content", ""), end="")

        # GET /api/v1/approvals -> tenant-scoped Art. 14 queue
        queue = await gateway.list_approvals(status="pending", risk_level="high_risk")
        for item in queue["tickets"]:
            print(item["id"], item["purpose_id"], item["risk_tier"])
        if queue["tickets"]:
            ticket = await gateway.get_approval(queue["tickets"][0]["id"])
            decision = await gateway.approve(ticket["id"], reviewer_id="dpo@acme.example", rationale="Reviewed")
            print(decision["ticket"]["status"])

        verification = await gateway.verify_audit()
        checkpoint = await gateway.audit_checkpoint()
        print(verification["valid"], checkpoint["seq"], checkpoint["head_hash"])

        bundle = await gateway.download_evidence_bundle()
        print(len(bundle), "bytes")

asyncio.run(main())
```

The approval API accepts `GET /api/v1/approvals` query parameters `status` (`pending`, `approved`, `rejected`, `all`), `risk_level` and pagination, and returns `tickets` with `counts`. `reject` requires a `rationale`; `approve` accepts an optional one.

## OpenAPI contract and TypeScript client

The live FastAPI schema is exported to [`docs/openapi.json`](openapi.json) (OpenAPI 3.1). A pytest check (`tests/test_openapi_export.py`) fails when the exported file drifts from the application, so regenerate it whenever routes or models change:

```bash
python -c "import json, pathlib; from compliance_harness.config import PolicyConfig; from compliance_harness.main import create_app; pathlib.Path('docs/openapi.json').write_text(json.dumps(create_app(PolicyConfig.load('config.yaml')).openapi(), indent=2, sort_keys=True) + '\\n')"
```

A dependency-free TypeScript client lives in [`clients/typescript/client.ts`](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/clients/typescript/client.ts) with usage notes in [`clients/typescript/README.md`](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/clients/typescript/README.md). It covers `/api/v1/chat/completions`, `/api/v1/policy/simulate`, `/api/v1/approvals` (list and decisions) and `/api/v1/audit/verify` using the global `fetch` API.

## Rule Plugin SDK

Custom deterministic rules can be loaded from Python without editing the YAML policy engine. See [Policy as Code](policy-as-code.md#rule-plugin-sdk) for the protocol, registry, safe fallback behavior and `compliance_harness.rules` entry-point setup.

## CLI

Install with `pip install "enterprise-ai-compliance-harness[all]"`, then `ai-harness --help`. The global `--config` option (or `AIH_CONFIG`) selects the policy file. A source checkout uses the editable install described in `CONTRIBUTING.md`.

### Gateway, demo and diagnostics

```bash
ai-harness demo                                    # zero-key offline demo with sample EU AI Act data
ai-harness --config config.yaml serve
ai-harness --config config.yaml check-config
ai-harness --config config.yaml inspect
ai-harness --config config.yaml inspect --classify "Rank these candidates for hiring"
ai-harness --config config.yaml export-register --out register.json
```

### Built-in MCP server

```bash
ai-harness --config config.yaml mcp-serve
```

Runs a stdio JSON-RPC 2.0 MCP server (standard library only, line-delimited JSON). It exposes three read/simulate tools: `classify_eu_ai_act`, `simulate_policy` and `verify_audit_chain`. Tool responses never include raw prompts or PII, `simulate_policy` never calls a model and never writes audit state, and `verify_audit_chain` only reports chain verification metadata.

### Audit

```bash
ai-harness --config config.yaml audit verify
ai-harness --config config.yaml audit checkpoint --out checkpoint.json
ai-harness --config config.yaml audit verify-checkpoint checkpoint.json
ai-harness --config config.yaml audit verify-checkpoint checkpoint.json --bundle evidence.zip
```

`audit verify` verifies the SHA-256 hash chain (and HMAC signatures when configured) and reports the first broken sequence number, or exits non-zero on tampering. `audit checkpoint` exports `seq`, `head_hash`, `event_count`, `timestamp`, `policy_sha256` and, with `AIH_AUDIT_SIGNING_KEY` set, an HMAC-SHA256 signature. `audit verify-checkpoint` compares that archived checkpoint with the live database (or `--bundle` evidence pack) and detects truncation, replacement and signature mismatches. `--json` emits machine-readable output.

### Webhook delivery log

```bash
ai-harness --config config.yaml webhooks list
ai-harness --config config.yaml webhooks list --status dead_letter --tenant acme --json
ai-harness --config config.yaml webhooks retry-failed --tenant acme
```

`webhooks list` shows persisted delivery attempts (event, URL, status, attempts, HTTP status code). `webhooks retry-failed` re-signs and re-sends dead-lettered rows from the stored metadata-only payload.

### Reports and evidence

```bash
ai-harness --config config.yaml report inventory --format json
ai-harness --config config.yaml report audit-export --out audit.json
ai-harness --config config.yaml report cbom --out cbom.json
ai-harness --config config.yaml report ropa --out ropa.json --tenant acme --locale en
ai-harness --config config.yaml report bundle --out evidence.zip --tenant acme --locale en
ai-harness report verify-bundle evidence.zip
ai-harness report verify-bundle evidence.zip --json
```

`report ropa` exports a GDPR Art. 30 Record of Processing Activities (RoPA) scoped to the tenant. `report bundle` builds the signed compliance evidence pack (manifest, Annex IV technical documentation draft, Art. 49 register, audit chain and verification proof, CBOM, RoPA, FRIA checklist template, disclaimer). `report verify-bundle` checks file checksums, the file list and the HMAC signature; pass `--signing-key` or set `AIH_AUDIT_SIGNING_KEY` to verify signatures.

### API keys

```bash
ai-harness keys create --tenant acme --role admin --name bootstrap
ai-harness keys create --tenant acme --role reviewer --name dpo
ai-harness keys list
ai-harness keys revoke <key_id>
```

Roles: `admin`, `reviewer`, `auditor`, `client`. Only the SHA-256 hash and 12-character prefix are stored.

### Policy as code

```bash
ai-harness policy validate policy.yaml
ai-harness policy hash policy.yaml
ai-harness policy diff old.yaml new.yaml
```

## HTTP API overview

| Method | Path | Notes |
| --- | --- | --- |
| `GET` | `/api/v1/health` | No auth, no rate limit; adapters, version, policy version, auth mode |
| `GET` | `/api/v1/auth/me` | Caller tenant, role, key prefix, auth mode |
| `POST` | `/api/v1/chat/completions` | OpenAI-compatible; `stream: true` for SSE |
| `POST` | `/api/v1/policy/simulate` | Dry-run classifier, PII, risk tier, Art. 14/50 decisions |
| `GET` | `/api/v1/register/purposes` | Art. 49 / Art. 6(3) purpose register |
| `POST` | `/api/v1/tools/evaluate` | `ALLOW` / `BLOCK` / `REQUIRE_APPROVAL`, redacted arguments |
| `GET` | `/api/v1/approvals` | Tenant-scoped list with `status`, `risk_tier` filters and counts |
| `GET` | `/api/v1/approvals/{ticket_id}` | One ticket |
| `POST` | `/api/v1/approvals/{ticket_id}/approve` | Reviewer decision with `reviewer_id` and optional `rationale` |
| `POST` | `/api/v1/approvals/{ticket_id}/reject` | Reviewer decision with required `rationale` |
| `GET` | `/api/v1/audit/events` | Tenant-scoped audit records |
| `GET` | `/api/v1/audit/verify` | Chain verification result |
| `GET` | `/api/v1/audit/checkpoint` | Signed chain-head checkpoint for external anchoring |
| `GET` | `/api/v1/audit/export` | Verifiable hash-only audit export (JSON or Markdown) |
| `GET` | `/api/v1/webhooks/deliveries` | Tenant-scoped webhook delivery log (admin/auditor) |
| `GET` | `/api/v1/reports/inventory` | Annex IV-style inventory (JSON or Markdown) |
| `GET` | `/api/v1/reports/audit-export` | Audit export via reports |
| `GET` | `/api/v1/reports/cbom` | CycloneDX CBOM |
| `GET` | `/api/v1/reports/ropa` | GDPR Art. 30 Record of Processing Activities (tenant scoped) |
| `GET` | `/api/v1/reports/bundle` | Signed evidence pack ZIP |
| `GET` | `/metrics` | Prometheus text exposition |

## Streaming example

The SDK exposes typed iterators (`gateway.chat_stream(...)` / `async for chunk in gateway.chat_stream(...)`). The raw HTTP stream remains available:

```python
import httpx

with httpx.stream(
    "POST",
    "http://127.0.0.1:8080/api/v1/chat/completions",
    headers={"x-api-key": "aih_..."},
    json={
        "model": "gpt-4o-mini",
        "stream": True,
        "messages": [{"role": "user", "content": "Hello"}],
        "metadata": {"locale": "en"},
    },
) as response:
    for line in response.iter_lines():
        if line:
            print(line)
```

Events are OpenAI-compatible `chat.completion.chunk` objects ending in `data: [DONE]`. The final chunk carries the `compliance` block; when `transparency.stream_final_marker` is enabled, an SSE comment with the localized disclosure is emitted before completion.
