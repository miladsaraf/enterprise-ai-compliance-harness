# Industry Policy Pack Library

Ready-to-validate `PolicyBundle` files for common EU AI Act and GDPR use cases. Every pack is validated by `ai-harness policy validate` in CI and in the test suite.

| Pack | File | Focus | Default posture |
| --- | --- | --- | --- |
| Banking (EU) | [`banking-eu.yaml`](banking-eu.yaml) | Credit scoring, fraud/AML review, Annex III human oversight, strict PII | `high_risk` requires Art. 14 approval, PII fail-closed, RAG min score 0.75 |
| HR & Recruitment (EU) | [`hr-recruitment-eu.yaml`](hr-recruitment-eu.yaml) | CV screening, interview scoring, mandatory human review, workplace emotion ban | `high_risk` requires approval, candidate rejection tool gated |
| Healthcare (EU) | [`healthcare-eu.yaml`](healthcare-eu.yaml) | Triage support, strict health-data redaction, high grounding threshold | RAG min score 0.85 with citations, clinical tools need approval |
| SaaS Support (EU) | [`saas-support-eu.yaml`](saas-support-eu.yaml) | Customer support chatbot, Art. 50 disclosure, balanced latency | Limited-risk transparency, destructive tools blocked, payments gated |
| Minimal GDPR | [`minimal-gdpr.yaml`](minimal-gdpr.yaml) | Lightweight GDPR + PII + audit trail starter | PII redaction, hash-only audit, no mandatory HITL queue |

## How to use a pack

```bash
# 1. Validate the selected pack
ai-harness policy validate policies/banking-eu.yaml

# 2. Start the gateway with it
ai-harness --config policies/banking-eu.yaml serve

# 3. Review the effective policy hash
ai-harness policy hash policies/banking-eu.yaml
```

Each pack is a versioned `PolicyBundle` (`apiVersion: compliance.miladsaraf.com/v1`). Fork a pack and change `metadata.version` so policy changes go through review and `ai-harness policy diff`. Packs are configurable engineering defaults, not a legal determination or conformity assessment. See [`docs/policy-as-code.md`](../docs/policy-as-code.md).
