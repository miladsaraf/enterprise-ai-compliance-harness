# Interactive Compliance Demo

Try the compliance pipeline directly in your browser. This page needs no Python, no Docker, no API key and no network calls: the deterministic rule engine, PII redaction preview and SHA-256 audit chain run entirely in the page.

Live URL: <https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/>. Direct asset: [assets/playground.html](assets/playground.html).

[Open the interactive demo full screen](assets/playground.html)

<iframe src="../assets/playground.html" title="Interactive Compliance Demo" loading="lazy" style="width: 100%; height: 1180px; border: 1px solid #e3e0da; border-radius: 10px;"></iframe>

## What you can test

- **Five realistic EU AI Act scenarios:** banking credit scoring, HR CV screening, healthcare triage, prohibited social scoring and a SaaS customer chatbot with email, IBAN and phone PII.
- **Deterministic classification:** Art. 5 prohibited practices, Annex III high-risk use cases and Art. 50 transparency triggers, with legal references and matched rule IDs.
- **PII redaction diff:** original input, redacted preview with placeholders and restored text, showing reversible redaction without a model call.
- **Hash-chained audit trail:** each decision appends a SHA-256 event linked to the previous hash. Use **Tamper entry #1** to change a stored payload without recomputing its hash, then **Verify chain** to see the exact broken sequence detected.
- **Five languages and light/dark themes:** English, German, French, Italian and Spanish; no external assets, CDNs or tracking.

The browser engine mirrors the default `config.yaml` rules and the composite hashing scheme used by the gateway. For the real FastAPI pipeline, evidence bundles and signed audit trail, run `ai-harness demo` locally and open `/console/`.
