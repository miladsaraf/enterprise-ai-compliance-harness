# Policy as Code

All compliance behavior is driven by a YAML policy. The same file can be a plain `PolicyConfig` (as in the repository root `config.yaml`) or a versioned `PolicyBundle` envelope for change control:

```yaml
apiVersion: compliance.miladsaraf.com/v1
kind: PolicyBundle
metadata:
  version: "2027.01"
  description: "Production policy bundle"
spec:
  default_locale: de
  supported_locales: [de, en, fr]
  default_risk_level: limited_risk
  default_legal_reference: "Art. 50(1) Regulation (EU) 2024/1689"
  fail_mode_by_risk:
    prohibited: closed
    high_risk: closed
    limited_risk: open
    minimal_risk: open
  # ... service, upstream, audit, auth, rate_limit, adapters, system,
  # transparency, rules, tools, purposes, tenant_overrides
```

`metadata.version` becomes the effective `policy_version` when no explicit version is given. Any custom keys are rejected by the Pydantic schema if they are not part of the model.

## Industry policy packs

Five ready-to-validate `PolicyBundle` files ship in [`policies/`](https://github.com/miladsaraf/enterprise-ai-compliance-harness/tree/main/policies) and are validated by `ai-harness policy validate` in CI and pytest:

| Pack | File | Focus |
| --- | --- | --- |
| Banking (EU) | [`banking-eu.yaml`](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/policies/banking-eu.yaml) | Credit scoring, fraud/AML review, Annex III human oversight, strict PII |
| HR & Recruitment (EU) | [`hr-recruitment-eu.yaml`](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/policies/hr-recruitment-eu.yaml) | CV screening, interview scoring, mandatory human review |
| Healthcare (EU) | [`healthcare-eu.yaml`](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/policies/healthcare-eu.yaml) | Triage support, strict health-data redaction, high grounding threshold |
| SaaS Support (EU) | [`saas-support-eu.yaml`](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/policies/saas-support-eu.yaml) | Customer support chatbot, Art. 50 disclosure, balanced latency |
| Minimal GDPR | [`minimal-gdpr.yaml`](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/policies/minimal-gdpr.yaml) | Lightweight GDPR + PII + audit trail starter |

```bash
ai-harness policy validate policies/banking-eu.yaml
ai-harness --config policies/banking-eu.yaml serve
```

Fork a pack, bump `metadata.version` and review the diff with `ai-harness policy diff` before deployment. Packs are configurable engineering defaults, not a legal determination. A quick selector is in [`policies/README.md`](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/policies/README.md).

## Validation

```bash
ai-harness policy validate config.yaml
ai-harness check-config
```

Validation checks the Pydantic schema, compiles every classifier and tool regex, validates purpose definitions and tenant overrides (including rule-id collisions), and reports the adapter matrix.

## Hashing and diffing

```bash
ai-harness policy hash config.yaml
ai-harness policy diff old-policy.yaml new-policy.yaml
```

The hash is a stable SHA-256 over the canonical policy document (excluding secrets loaded from environment variables) and is exposed as `policy_version` in `/api/v1/health`, chat responses and evidence manifests. The diff reports added, removed and changed keys as structured JSON or text so policy changes can go through code review like any other change.

## Rule hooks

Classifier rules support regex and keyword matching with risk-tier overrides:

```yaml
rules:
  - id: annex3_recruitment
    pattern: "(recruit|hiring|applicant|cv|resume|bewerbung)"
    keywords: ["candidate ranking", "cv screening"]
    risk_level: high_risk
    legal_reference: "Annex III(4) Regulation (EU) 2024/1689"
    reason: "Employment and worker-management use case."
    approval_required: true
```

Tool rules use `tool_pattern` (compiled regex) with `decision: ALLOW | BLOCK | REQUIRE_APPROVAL`, a risk level and a reason. `high_risk_decision` defines the fallback for high-risk calls without an explicit rule.

## Rule Plugin SDK

`compliance_harness.plugins` adds deterministic custom rules to the classifier without changing YAML policies. A plugin implements the `RulePlugin` protocol (`plugin_id` plus `evaluate(text)`) and returns `PluginRuleMatch` records. Matches merge with YAML matches for risk escalation, legal references and audit metadata. Built-in YAML rule IDs always take precedence, and invalid matches, plugin exceptions and broken entry points are logged and skipped so a plugin failure cannot break requests.

```python
from compliance_harness.config import PolicyConfig
from compliance_harness.core.classifier import RiskClassifier
from compliance_harness.plugins import PluginRuleMatch, RulePluginRegistry

class SecretProjectPlugin:
    plugin_id = "secret-project"

    def evaluate(self, text: str):
        if "secret project" in text.lower():
            return (
                PluginRuleMatch(
                    rule_id="custom_secret_project",
                    risk_level="high_risk",
                    category="custom_governance",
                    legal_reference="Internal AI Governance Policy §4",
                    description="Classified project requires human approval.",
                    matched_terms=("secret project",),
                ),
            )
        return ()

registry = RulePluginRegistry()
registry.register(SecretProjectPlugin())
classifier = RiskClassifier(PolicyConfig.load("config.yaml").rules, plugins=registry)
assert classifier.classify("Summarise the secret project plan.").risk_level == "high_risk"
```

To register plugins without code changes at startup, publish an entry point in the `compliance_harness.rules` group that resolves to a plugin instance or a zero-argument factory:

```toml
[project.entry-points."compliance_harness.rules"]
secret-project = "my_package.rules:SecretProjectPlugin"
```

`ai-harness serve`, `ai-harness demo`, `ai-harness inspect` and the built-in simulator discover this entry-point group automatically via `load_entry_point_plugins()`. `RulePluginRegistry` also supports explicit `register`, `unregister`, `plugin_ids` and `evaluate` calls for embedding and tests. Plugins must be pure and synchronous: return matches without network access, model calls or side effects. Evidence packs and policy hashes continue to cover the YAML policy; record plugin versions in your change-management process.

## Art. 6(3) documented exceptions

Purposes and policy entries carry `documented_exception` records. When a listed high-risk use is exempt under Art. 6(3), record the narrow procedural task, improvement of a completed human activity or pattern detection rationale, the responsible person and the date. Exceptions are evidence, not automatic overrides: the classifier rules and risk tier remain explicit so reviewers can see exactly what was configured.

## Tenant overrides

`tenant_overrides` maps a tenant ID to a partial policy override (rules, tool rules, fail modes, disclosures). `TenantPolicyRegistry` resolves the effective policy per tenant without mutating rule IDs across tenants. The evidence bundle and `/api/v1/auth/me` make the tenant context visible.

## Dry-run simulator

`POST /api/v1/policy/simulate` (and the Console **Policy Simulator** tab) runs the real deterministic pipeline without calling an upstream model:

Request:

```json
{
  "prompt": "Rank these candidates for our hiring decision: Alice, Bob.",
  "locale": "en",
  "purpose_id": "recruitment_screening",
  "tool": null,
  "require_approval": true,
  "record_audit": false
}
```

Response fields include the matched rule, `risk_level`, `blocked`, `approval_required`, `tool_decision`, PII preview counts, transparency decision and `recorded`. By default no audit event is written and no upstream call is made; `record_audit: true` records a `policy_simulated` event for auditability of simulations.

## Updating policy safely

1. Edit the policy file and run `ai-harness policy validate`.
2. Diff against the deployed version with `ai-harness policy diff`.
3. Run the simulator for representative prompts and tool calls.
4. Deploy and confirm the new `policy_version` on `/api/v1/health`.
5. Export a fresh evidence pack so the manifest pins the new policy hash.
