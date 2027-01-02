<p align="center">
  <img src="assets/logo.svg" alt="Enterprise AI Compliance Harness logo" width="460">
</p>

# Enterprise AI Compliance Harness

![Enterprise AI Compliance Harness architecture banner](assets/banner.svg)

Documentation for the self-hosted EU AI Act and GDPR runtime enforcement gateway.

**Try it live in your browser:** [Interactive Compliance Demo](https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/) — deterministic Art. 5 / Annex III / Art. 50 classification, PII redaction and restore diff, and a SHA-256 audit chain with a tamper button. No install, no server and no API key.

## Visual Tour

All screenshots were captured from a live `ai-harness demo` server and the static playground with Chromium at 2x device scale. `cli-demo.svg` shows verbatim output from real `ai-harness` commands. The minimal shield-check logo lives in `assets/logo.svg` and `assets/logo-mark.svg`.

| Executive Scorecard (light) | Executive Scorecard (dark) |
| --- | --- |
| ![Executive Scorecard light](assets/console-overview-light.png) | ![Executive Scorecard dark](assets/console-overview-dark.png) |

| Policy Simulator | Approval Queue |
| --- | --- |
| ![Policy Simulator](assets/console-simulator.png) | ![Approval queue with ticket drawer](assets/console-approvals.png) |

| Audit & Evidence (verified chain + checkpoint) | Mobile view (390x844) |
| --- | --- |
| ![Audit and Evidence](assets/console-audit.png) | ![Mobile console](assets/console-mobile.png) |

| Interactive Playground (valid chain) | Interactive Playground (tampered chain caught) |
| --- | --- |
| ![Playground valid chain](assets/playground-valid.png) | ![Playground tampered chain](assets/playground-tampered.png) |

![CLI verification demo](assets/cli-demo.svg)

Start with zero keys and zero network calls:

```bash
pip install enterprise-ai-compliance-harness
ai-harness demo   # console at http://127.0.0.1:8080/console/
```

- [Architecture](architecture.md)
- [EU AI Act Mapping](eu-ai-act-mapping.md)
- [Security and RBAC](security-and-rbac.md)
- [Policy as Code](policy-as-code.md)
- [Deployment](deployment.md)
- [SDK and CLI](sdk-and-cli.md)
- [Benchmarks](benchmarks.md)
- [Interactive Demo](playground.md)
- [Runbook](runbook.md)

![Architecture diagram](assets/architecture.svg)

Industry policy packs live in [`policies/`](https://github.com/miladsaraf/enterprise-ai-compliance-harness/tree/main/policies) (banking, HR recruitment, healthcare, SaaS support and minimal GDPR). Framework integration examples (OpenAI Python SDK, LangChain, LiteLLM and CrewAI-style agents) live in [`examples/`](https://github.com/miladsaraf/enterprise-ai-compliance-harness/tree/main/examples). The built-in MCP server starts with `ai-harness mcp-serve` and exposes `classify_eu_ai_act`, `simulate_policy` and `verify_audit_chain`.

Project governance files live in the repository root: [README](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/README.md), [SECURITY](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/SECURITY.md), [CONTRIBUTING](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/CONTRIBUTING.md), [CODE_OF_CONDUCT](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/CODE_OF_CONDUCT.md) and [CHANGELOG](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/CHANGELOG.md).

Readme languages: [English](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/README.md) · [Deutsch](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/README.de.md) · [Français](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/README.fr.md) · [Italiano](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/README.it.md) · [Español](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/README.es.md).

Interactive demos without a model or API key: the [browser demo](https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/), `ai-harness demo`, `hf_space/` (Gradio Space source) and the five-language Web Console at `/console/` with an Executive Scorecard and one-click EU AI Act sample scenarios. The exported OpenAPI contract is in [`openapi.json`](openapi.json), the TypeScript client is in [`clients/typescript/`](https://github.com/miladsaraf/enterprise-ai-compliance-harness/tree/main/clients/typescript) and custom rules can be registered with the Rule Plugin SDK documented in [Policy as Code](policy-as-code.md). Machine-readable project index: [llms.txt](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/llms.txt). Citation metadata: [CITATION.cff](https://github.com/miladsaraf/enterprise-ai-compliance-harness/blob/main/CITATION.cff).

> **Disclaimer:** This software is a technical runtime enforcement and evidence layer. It is not legal advice, a legal opinion, or a regulatory certification.
