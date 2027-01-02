---
title: Enterprise AI Compliance Harness Playground
emoji: ⚖️
colorFrom: indigo
colorTo: blue
sdk: gradio
app_file: app.py
pinned: false
license: mit
short_description: Zero-LLM EU AI Act classifier, PII redaction and audit chain demos
---

<p align="center">
  <img src="logo-mark.svg" alt="Enterprise AI Compliance Harness logo" width="72">
</p>

# Enterprise AI Compliance Harness Playground

Interactive, zero-LLM, zero-API-key demos of the deterministic controls in the
[Enterprise AI Compliance Harness](https://github.com/miladsaraf/enterprise-ai-compliance-harness)
(current release: [v2.0.0](https://github.com/miladsaraf/enterprise-ai-compliance-harness/releases/tag/v2.0.0)):

1. **EU AI Act classifier** with preloaded European sample scenarios: prohibited social scoring
   (Art. 5), recruitment CV screening and banking credit scoring (Annex III high-risk),
   a customer chatbot with PII and synthetic content disclosure (Art. 50).
2. **Live PII redaction preview** using `llm-pii-shield` when installed, with an honest status
   message when the package is unavailable.
3. **Policy-as-code simulation and hash-chained audit trail** with a working **Tamper entry #2**
   button that changes a stored payload and shows the chain verification fail with the exact
   broken sequence number. **Reset chain** restores a valid chain.

No model provider and no API key are required. The bundled `config.yaml` mirrors the repository
policy; the Space calls the real deterministic classifier, tool rules, transparency service,
PII adapter and hash-chain functions from the published Python package.

**Also try:** the [zero-server browser playground](https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/)
and the [five-language operator console](https://miladsaraf.github.io/enterprise-ai-compliance-harness/)
documented in the repository README.

> Technical runtime enforcement and evidence demos only. Not legal advice, a legal opinion, or a
> regulatory certification.

## Run locally

```bash
pip install -r requirements.txt
python app.py
```

## Test the handlers without Gradio

The core functions in `app.py` (classification, redaction preview, policy simulation, hash chain
build/verify/tamper and UI helpers) are plain Python and are covered by `tests/test_hf_space.py`
in the main repository.
