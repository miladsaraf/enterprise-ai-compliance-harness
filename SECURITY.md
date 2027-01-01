# Security Policy

## Supported versions

| Version | Supported |
| --- | --- |
| 1.x | yes |
| 0.4.x | security fixes only |

## Reporting a vulnerability

Report suspected vulnerabilities privately by email to **info@miladsaraf.com** with the subject `Security report: enterprise-ai-compliance-harness`. Do not open a public issue for security problems.

Include:

- affected version or commit,
- a description of the issue and the impacted component,
- reproduction steps or a proof of concept,
- impact assessment and any known mitigation.

You will receive an acknowledgement within a reasonable time. Please allow time for a fix and coordinated disclosure before publishing details. Do not access data that does not belong to you and do not run denial-of-service or destructive tests against shared or production systems.

## Scope

In scope: the gateway API, authentication and RBAC, tenant isolation, policy engine, approval queue, audit chain, evidence bundle generation and verification, Web Console, CLI, SDK, Helm chart and container configuration in this repository.

Out of scope: the third-party ecosystem packages (`llm-pii-shield`, `rag-grounding-gate`, `agent-approval`, `pqc-cbom-scan`, `llm-edge-runtime`) — report those to their respective maintainers — and vulnerabilities in upstream model providers or infrastructure you operate.

## Secure deployment reminders

- Set `auth.mode: required` in shared and production environments; the default `disabled` mode is for local development only.
- Set `AIH_AUDIT_SIGNING_KEY` to a strong secret and keep it outside the repository.
- Terminate TLS in front of the service and do not expose the API directly to untrusted networks without authentication and rate limiting.
- Run the supplied container as non-root with a read-only root filesystem (the Helm chart enforces both).
- See `docs/security-and-rbac.md` and `docs/runbook.md` for key rotation, backup and incident response.
