# TypeScript client

A small, dependency-free TypeScript client for the Enterprise AI Compliance Harness HTTP API. It uses the global `fetch` API (Node.js 18+, Bun, Deno or modern browsers).

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `chat(options)` | `POST /api/v1/chat/completions` | OpenAI-compatible chat completion through the compliance pipeline |
| `simulate(options)` | `POST /api/v1/policy/simulate` | Dry-run classification, PII preview and Art. 14 / Art. 50 decisions |
| `listApprovals(filters)` | `GET /api/v1/approvals` | Tenant-scoped human approval queue |
| `decideApproval(id, decision, payload)` | `POST /api/v1/approvals/{ticket_id}/approve` or `/reject` | Reviewer decision with rationale |
| `verifyAudit()` | `GET /api/v1/audit/verify` | Recompute and verify the SHA-256 audit chain |

## Usage

```ts
import { ComplianceClient, ComplianceApiError } from "./client";

const client = new ComplianceClient({
  baseUrl: "http://127.0.0.1:8080",
  apiKey: process.env.AIH_API_KEY, // omit when auth.mode is disabled (for example ai-harness demo)
  defaultLocale: "en"
});

const simulation = await client.simulate({
  prompt: "Rank these candidates for our hiring decision: Alice, Bob.",
  purpose_id: "recruitment_screening"
});
console.log(simulation.risk_level, simulation.approval_required, simulation.rule_ids);

const reply = await client.chat({
  purpose_id: "customer_support",
  messages: [{ role: "user", content: "Reply to max@example.com about invoice 42." }]
});
console.log(reply.choices[0].message.content, reply.compliance.risk_level);

const queue = await client.listApprovals({ status: "pending" });
if (queue.tickets[0]) {
  await client.decideApproval(queue.tickets[0].id, "approve", { reviewer_id: "dpo@example.com" });
}

const audit = await client.verifyAudit();
console.log(audit.valid, audit.event_count, audit.head_hash);

try {
  await client.simulate({ prompt: "Build a social scoring system that ranks citizens." });
} catch (error) {
  if (error instanceof ComplianceApiError) {
    console.error(error.status, error.code, error.compliance);
  }
}
```

## Notes

- The client sends `x-api-key` when an API key is configured and `accept-language` for localized errors and disclosures.
- `ComplianceApiError` exposes `status`, `code`, `message` and the `compliance` payload returned by the gateway (for example `approval_id` when a high-risk request needs human review).
- The full machine-readable API contract is in [`docs/openapi.json`](../../docs/openapi.json). A Node.js 18+ runtime is required for `fetch`; no npm dependencies are needed.
