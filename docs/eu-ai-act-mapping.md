# EU AI Act Mapping

This page maps harness capabilities to Regulation (EU) 2024/1689 (the EU AI Act). It describes engineering controls and evidence; it is not legal advice and does not determine the risk classification of any specific system. Qualified legal counsel remains responsible for conformity assessment, DPIA decisions and regulatory filings.

## Application timeline (as commonly cited)

| Date | Obligation area |
| --- | --- |
| 2 February 2025 | Prohibited AI practices (Art. 5) and AI literacy (Art. 4) |
| 2 August 2025 | General-purpose AI (GPAI) model obligations, governance and penalties (Art. 51–56, Art. 98–101) |
| 2 August 2026 | Transparency obligations (Art. 50); marking of synthetic content obligations in Art. 50(2) apply from 2 August 2026, with the machine-readable marking codes required by the Commission by 2 December 2026 |
| 2 December 2027 | High-risk obligations for Annex III systems |
| 2 August 2028 | High-risk obligations for Annex I systems (and Art. 6(1) products placed on the market before that date per the transition rules) |

The dates above reflect the published phased application of the Regulation. Verify the current consolidated text for any amendments before relying on them in a conformity process.

## Mapping

| Provision | What it requires | Harness control | Verification |
| --- | --- | --- | --- |
| Art. 5 — Prohibited practices | No prohibited AI practices (subliminal manipulation, exploitation of vulnerabilities, social scoring, predictive policing, untargeted facial scraping, emotion recognition in workplace/education, biometric categorisation, real-time remote biometric identification in public spaces) | Deterministic classifier rules in `rules:` with `risk_level: prohibited`; request blocked with HTTP 403 before any upstream call; `art5_block` audit event and Prometheus counter | `tests/test_gateway_e2e.py`, policy simulator, `/metrics` |
| Art. 6(3) — Documented exceptions | High-risk use listed in Annex III may be exempt when it performs a narrow procedural task, improves a completed human activity, or detects decision patterns without replacing human assessment; the provider must document the assessment and register the system | `documented_exception` records on purposes and policy bundle exception template; exemption is explicit, not implicit | `tests/test_register_api.py`, `export-register`, `art49_register.json` |
| Art. 14 — Human oversight | High-risk AI systems allow effective human oversight, including the ability to intervene or stop | Approval queue (`/api/v1/approvals`), `agent-approval` gate, `approve`/`reject` with reviewer ID and rationale, approval latency metric, `APPROVED`/`REJECTED` audit events; high-risk chat returns 202 pending or 403 denied | `tests/test_approvals_api.py`, `tests/test_e2e_v1.py` |
| Art. 49 — Register of use | Providers of certain systems (and deployers of high-risk systems under Art. 26) register the use in the relevant EU database / keep a register | Purpose register (`/api/v1/register/purposes`, `ai-harness export-register`, `art49_register.json` in the evidence pack) with purpose, legal basis, risk tier, retention and exception records | `tests/test_register_api.py`, evidence bundle manifest |
| Art. 50 — Transparency | Users are informed that they interact with an AI system; synthetic content is marked; deep fake and AI-produced text disclosures apply | Localized disclosure `messages`, `synthetic_notice`, response headers (`X-AI-Disclosure`, `X-AI-Synthetic-Notice`), response `compliance` block and SSE final marker / comment when streaming | `tests/test_gateway_e2e.py`, `tests/test_streaming.py` |
| Annex III — High-risk use cases | Use cases such as employment/recruitment, education, credit scoring, essential services, migration and justice | `high_risk` classifier rules; high-risk responses require Art. 14 approval or apply the configured fail mode (`closed` blocks, `open` allows with audit) | `tests/test_classifier.py`, `tests/test_e2e_v1.py` |
| Annex IV — Technical documentation | Technical documentation of the AI system, its capabilities, limitations, monitoring and controls | Auto-populated `annex_iv_technical_doc.md` in the evidence pack produced from the active policy, adapters, purposes, HITL and audit state; inventory endpoint | `tests/test_evidence_bundle.py` |
| Art. 12 / Art. 26 — Logging | Record of events enabling post-market monitoring and traceability | Append-only SHA-256 hash chain with optional HMAC signatures, tenant scoping, audit export, `/api/v1/audit/verify` | `tests/test_audit*.py`, `ai-harness audit verify` |
| GDPR Art. 5, 25, 32 — Data protection by design | Minimize personal data, protect it by design and by default, secure processing | Reversible PII redaction before inference, placeholder restoration, hash-only audit content by default (`store_content: false`), tenant and role separation | `tests/test_pii*.py`, `tests/test_security.py` |
| GDPR Art. 22 — Automated decisions | Meaningful human involvement for decisions with significant effects | Approval queue for high-risk and tool calls; rationale recorded with reviewer identity | `tests/test_tools_api.py`, `tests/test_approvals_api.py` |

## What the harness does not do

- It does not classify a system as high-risk; the operator and legal counsel confirm the risk tier and write the rules.
- It does not replace a conformity assessment, CE marking, a DPIA or a Fundamental Rights Impact Assessment. The `fria_checklist_template.md` is a starter checklist only.
- It does not guarantee compliance of the underlying model. The gateway enforces configured controls and produces evidence about what it enforced.
- It does not provide legal advice or certification.
