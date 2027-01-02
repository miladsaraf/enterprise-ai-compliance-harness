[English](README.md) | **[Deutsch](README.de.md)** | [Français](README.fr.md) | [Italiano](README.it.md) | [Español](README.es.md)

<p align="center">
  <img src="docs/assets/logo.svg" alt="Enterprise AI Compliance Harness Logo" width="460">
</p>

# Enterprise AI Compliance Harness

> **Interaktive Demo direkt im Browser:** [Interactive Compliance Demo](https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/) — fünf Szenarien der KI-Verordnung, deterministische Klassifikation, PII-Redaktions- und Wiederherstellungsvergleich sowie eine SHA-256-Audit-Kette mit Manipulationsknopf. Ohne Installation, Konto oder Server.

[![CI](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/ci.yml)
[![Release](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/release.yml/badge.svg)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/releases/latest)
[![Docs](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/docs.yml/badge.svg)](https://miladsaraf.github.io/enterprise-ai-compliance-harness/)
[![PyPI](https://img.shields.io/pypi/v/enterprise-ai-compliance-harness)](https://pypi.org/project/enterprise-ai-compliance-harness/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-1f3a5f.svg)](https://www.python.org/)
[![GHCR](https://img.shields.io/badge/GHCR-ghcr.io%2Fmiladsaraf%2Fenterprise--ai--compliance--harness-2496ed?logo=github)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/pkgs/container/enterprise-ai-compliance-harness)

**Selbst gehostetes Gateway für die Durchsetzung und Nachweisführung von EU-KI-Verordnung (Verordnung (EU) 2024/1689) und DSGVO zur Laufzeit.**

Das Harness sitzt vor jedem OpenAI-kompatiblen Modell-Endpunkt und setzt Pflichten der KI-Verordnung direkt im Anfragepfad durch: Sperre verbotener Praktiken, menschliche Freigabe bei Hochrisiko-Anwendungen, reversible PII-Redaktion, RAG-Grounding-Prüfung, Tool-Governance, Transparenzhinweise, Streaming und ein manipulationserkennbares, hashverkettetes Audit-Protokoll. Compliance-Teams erhalten technische Laufzeitkontrollen und signierte Evidenzpakete; die rechtliche Bewertung bleibt bei qualifizierter Rechtsberatung.

> **Haftungsausschluss:** Diese Software ist eine technische Schicht für Durchsetzung und Nachweisführung. Sie ist **keine** Rechtsberatung, kein Rechtsgutachten und keine behördliche Zertifizierung. Risikoregeln, Verwendungszwecke, Tool-Richtlinien und Hinweise in `config.yaml` sind konfigurierbare technische Standardwerte. Qualifizierte Rechtsberatung bleibt für Konformitätsbewertungen, DPIA-Entscheidungen und regulatorische Meldungen verantwortlich.

---

## Schnellstart

```bash
# Installation (PyPI Release)
pip install enterprise-ai-compliance-harness

# Optional: alle Ökosystem-Adapter installieren (PII, RAG, HITL, PQC, Edge)
pip install "enterprise-ai-compliance-harness[all]"

# Demo mit einem Befehl, ohne API-Schlüssel: Offline-Mock-Upstream und Beispieldaten
# Konsole: http://127.0.0.1:8080/console/  |  API: http://127.0.0.1:8080/api/v1/health
ai-harness demo

# Produktions-Gateway (OpenAI-kompatibler Upstream)
export OPENAI_API_KEY=sk-... UPSTREAM_BASE_URL=https://api.openai.com/v1
ai-harness --config config.yaml check-config
ai-harness --config config.yaml serve   # API :8080, Konsole unter /console/

# Docker Compose (App + PostgreSQL 16 + OpenTelemetry Collector + Jaeger)
cp .env.example .env && docker compose up --build

# Python-SDK (synchroner Client)
from compliance_harness import ComplianceGateway
with ComplianceGateway("http://127.0.0.1:8080") as gateway:
    reply = gateway.chat(
        [{"role": "user", "content": "Kontakt max@example.com zu Rechnung 42."}],
        purpose_id="customer_support",
        locale="de",
    )
    print(reply["choices"][0]["message"]["content"], reply["compliance"]["risk_level"])

# Zero-LLM-Playground (Hugging-Face-Space-Quelle in hf_space/)
pip install -r hf_space/requirements.txt && python hf_space/app.py
```

Entwickeln aus einem Quellcode-Checkout (nur für Mitwirkende)? Siehe [CONTRIBUTING.md](CONTRIBUTING.md) für die editierbare Installation (`uv pip install -e ".[all,dev]"`).

---

## Für wen ist das?

| Zielgruppe | Nutzen |
| --- | --- |
| Plattform- und KI-Ingenieure | OpenAI-kompatible `base_url`, Demo mit einem Befehl, Beispiele für SDK und Frameworks, integrierter MCP-Server und Richtlinien-Simulator |
| Security- und GRC-Teams | Art.-5-Sperre zur Laufzeit, menschliche Freigabe nach Art. 14, reversible PII-Redaktion, Hashketten-Audit, GDPR-Art.-30-RoPA, signierte Evidenzpakete, signierte Webhooks und schlüssellos signierte Container-Images |
| Enterprise-Architekten | Selbst gehostetes Gateway auf SQLite oder PostgreSQL, Helm-Chart, OpenTelemetry und Prometheus sowie versionierte Richtlinienpakete für Banking, HR, Gesundheitswesen, SaaS-Support und minimales GDPR |

---

## Architektur

Client, Konsole oder SDK durchlaufen die Security-Middleware (Authentifizierung, RBAC, Rate Limit, Security-Header), danach den deterministischen Risikoklassifikator (Art. 5 / Anhang III / Art. 50). Verbotene Praktiken werden mit HTTP 403 und Audit-Eintrag blockiert, Hochrisiko-Anfragen in die Freigabewarteschlange nach Art. 14 geleitet, danach folgen PII-Redaktion, Aufruf des Upstream-Modells (JSON oder SSE-Streaming), PII-Wiederherstellung, RAG-Prüfung, Transparenzhinweis, hashverkettetes Audit und Metriken. Einzelheiten: [docs/architecture.md](docs/architecture.md). Vollständige Dokumentation: <https://miladsaraf.github.io/enterprise-ai-compliance-harness/>.

---

## Funktionsumfang von v2.0.0

**Neu in v2.0.0:** gemeinsamer Redis-Rate-Limit-Backend (`rate_limit.backend: redis`) für mehrere Replikate mit einem atomaren Lua-Skript; signierte Audit-Checkpoints (`GET /api/v1/audit/checkpoint`, `ai-harness audit checkpoint`, `ai-harness audit verify-checkpoint`) zur externen Verankerung des Kettenkopfs gegen Kürzung oder vollständigen Datenbankaustausch; persistendes Webhook-Zustellprotokoll (`webhook_deliveries`, Alembic-Revision `0002_webhook_deliveries`, `GET /api/v1/webhooks/deliveries`, `ai-harness webhooks list | retry-failed`) mit Prometheus-Zähler; vollständiges Python-SDK mit synchronem und asynchronem Client inklusive Streaming (`ComplianceGateway`, `AsyncComplianceGateway`); PostgreSQL-16- und Playwright-Chromium-Smoke-Jobs in CI sowie ein vollständiges Screenshot- und Demo-Paket (Konsole hell/dunkel/mobil, Simulator, Freigaben, Audit, Playground gültig/manipuliert, CLI-Terminal `cli-demo.svg`). Die Funktionen aus v1.3.0 bleiben erhalten: Executive Scorecard, 5-Sprachen-Parität (DE/EN/FR/IT/ES), serverlose interaktive Browser-Demo unter https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/, exportiertes OpenAPI-Schema (`docs/openapi.json`), TypeScript-Client (`clients/typescript/`), Rule-Plugin-SDK und Cosign-Signatur des GHCR-Images. SDK- und CLI-Befehle (inklusive Checkpoints, Webhook-Protokoll und Redis-Backend) stehen in [docs/sdk-and-cli.md](docs/sdk-and-cli.md); Betriebsabläufe und Checkpoint-Kadenz in [docs/runbook.md](docs/runbook.md). Branchen-Richtlinienpakete liegen in [`policies/`](policies/README.md), Integrationsbeispiele in [`examples/`](examples/).

| Bereich | Funktion |
| --- | --- |
| Gateway | `POST /api/v1/chat/completions` (OpenAI-kompatibel, lokalisierter `compliance`-Block und Header), echtes `stream: true` SSE mit Prüfungen vor dem Stream und platzhaltersicherer PII-Wiederherstellung |
| Sicherheit | Gehashte API-Schlüssel (`ai-harness keys create/list/revoke`), zeitkonstanter Digest-Vergleich, Rollen `admin`/`reviewer`/`auditor`/`client`, `auth.mode: disabled \| required`, Mandantentrennung bei Audit, Freigaben, Tools und Berichten, Token-Bucket-Rate-Limiting, Security-Header; ungültige oder widerrufene Schlüssel werden auch bei deaktiviertem Auth-Modus abgelehnt |
| Richtlinie als Code | Versioniertes `PolicyBundle`-YAML, Pydantic-Validierung, Regex-/Schlüsselwortregeln, Tool-Regeln, Mandanten-Overrides, Ausnahmen nach Art. 6(3); `policy validate \| diff \| hash`; Trockenlauf `POST /api/v1/policy/simulate` |
| Menschliche Aufsicht | Persistente, mandantengebundene Freigabewarteschlange (`/api/v1/approvals`), `agent-approval`-Gate, Genehmigen/Ablehnen mit Prüfer-ID und Begründung, Latenzmetriken |
| Datenschutz | Reversible PII-Redaktion vor der Inferenz und Wiederherstellung danach (`llm-pii-shield`); Audit-Inhalte standardmäßig nur als Hash |
| RAG-Prüfung | Grounding-, Zitations- und Prompt-Injection-Prüfung (`rag-grounding-gate`) |
| Tool-Governance | `POST /api/v1/tools/evaluate` liefert `ALLOW`, `BLOCK` oder `REQUIRE_APPROVAL`; Argumente werden vor der Speicherung redigiert |
| Evidenz | Signiertes Compliance-Evidenzpaket (`GET /api/v1/reports/bundle`, `ai-harness report bundle/verify-bundle`): Manifest, Annex-IV-Entwurf, Art.-49-Register, Audit-Kette mit Nachweis, CBOM, FRIA-Checkliste, Haftungsausschluss; die Prüfung lehnt nicht gelistete Dateien, doppelte Einträge, übermäßige Archive und Pfadmanipulation ab |
| Audit | Nebenläufigkeitssichere SHA-256-Hashkette mit optionalen HMAC-Signaturen, Mandantentrennung, Verifikations-Endpunkt und CLI; bricht ein Client mitten im Stream ab, wird ein `stream_aborted`-Ereignis geschrieben und die Kette bleibt gültig |
| Konsole | Build-freie europäische Web-Konsole unter `/console`: Anmeldung, Rollen-/Mandantenanzeige, Richtlinien-Simulator mit **Beispielszenarien** per Klick, Freigabefilter/Detailansicht/Entscheidungen, Audit-&-Evidenz-Tab, DE/EN/FR/IT/ES, hell/dunkel |
| Playground | Eigenständiger Gradio-Space in `hf_space/` (kein LLM, kein API-Schlüssel): deterministischer KI-Verordnungs-Klassifikator mit europäischen Beispielszenarien, Live-PII-Vorschau, Richtliniensimulation und Hashketten-Demo mit funktionierender Manipulations-Schaltfläche |
| Observability | Prometheus `/metrics` (keine Prompts, PII oder Mandanten-IDs in Labels), OpenTelemetry-Traces, strukturierte JSON-Logs |
| Persistenz | SQLite (ohne Einrichtung) oder PostgreSQL 16 über async SQLAlchemy und Alembic-Migrationen |
| Deployment | Mehrstufiges Dockerfile, Compose-Stack (Postgres + OTel + Jaeger), Helm-Chart mit nicht-rootigem, schreibgeschütztem Container, Probes, HPA, PDB, Ingress, Secret-Referenzen |
| Lieferkette | CI (Lint, Typen, Tests, YAML-/Richtlinien-/Helm-Prüfung); Release-Workflow bei `v*`-Tags (sdist/wheel, SPDX-SBOM, GHCR-Image mit Provenienz); Docs-Workflow baut MkDocs streng und veröffentlicht GitHub Pages |
| Dokumentation | READMEs auf Englisch, Deutsch, Französisch, Italienisch und Spanisch, MkDocs-Material-Seite, `llms.txt`, `CITATION.cff`, Beitrags-Vorlagen und Dependabot |

---

## Integrierte Ökosystem-Pakete

Fünf Begleitpakete sind optionale Extras (`pii`, `rag`, `hitl`, `pqc`, `edge`, `all`, `postgres`, `docs`). Jeder Adapter wird in `config.yaml` aktiviert, meldet seine Version auf `/api/v1/health` und folgt `fail_mode: closed | open`.

| Paket | Extra | Rolle im Harness |
| --- | --- | --- |
| `llm-pii-shield` | `pii` | Reversible PII-Erkennung und -Redaktion vor der Inferenz, Wiederherstellung danach |
| `rag-grounding-gate` | `rag` | Grounding-Wert, Zitations- und Prompt-Injection-Prüfung für RAG-Antworten |
| `agent-approval` | `hitl` | Human-in-the-Loop-Gate und Dateisystem-Brücke hinter der Freigabewarteschlange |
| `pqc-cbom-scan` | `pqc` | Post-Quanten-Kryptografie-Scan als CycloneDX-CBOM in Berichten und Evidenzpaketen |
| `llm-edge-runtime` | `edge` | Edge- und Budget-bewusster Laufzeitadapter für Routing-Entscheidungen |

---

## Interaktiver Playground und Web-Konsole

**Hugging-Face-Space (`hf_space/`)** — eigenständige Gradio-App ohne Modellanbieter und ohne API-Schlüssel:

- Deterministischer KI-Verordnungs-Klassifikator mit Beispielszenarien: verbotenes Social Scoring (Art. 5), Bewerberauswahl und Bonitätsprüfung im Bankwesen (Anhang III), Kunden-Chatbot mit PII, Kennzeichnung synthetischer Inhalte (Art. 50).
- Live-Vorschau der PII-Redaktion mit `llm-pii-shield`, sofern installiert, sonst mit ehrlicher Statusmeldung.
- Richtliniensimulation und SHA-256-hashverkettetes Audit-Protokoll mit **Kette prüfen**, **Eintrag #2 manipulieren** (zeigt die genaue defekte Sequenz) und **Kette zurücksetzen**.

**Web-Konsole (`/console/`)** — same-origin ohne Build-Schritt und ohne externe CDN-Aufrufe:

- **Anmeldung und Kontext:** optionale Anmeldung mit API-Schlüssel (im `sessionStorage`), sichtbare Rolle und Mandant bei aktivierter Authentifizierung.
- **Übersicht und Zwecke:** Health-Status, Adapterzustand, Richtlinienversion, Art.-49-Register.
- **Richtlinien-Simulator:** Beispielszenario per Klick laden und deterministisch klassifizieren, PII-Vorschau sowie Art.-14/50-Entscheidungen ohne Modellaufruf.
- **Freigaben:** Filter nach Status und Risikoklasse, Detailansicht, Genehmigen oder Ablehnen mit Begründung.
- **Audit und Evidenz:** Hashkette prüfen, `/metrics`-Momentaufnahme laden, signiertes Evidenzpaket als ZIP herunterladen.
- **Sprachen und Design:** DE/EN/FR/IT/ES mit automatischen Paritätstests der Übersetzungsschlüssel, heller und dunkler Modus.

---

## Benchmarks

Lokal gemessen mit `benchmarks/run_gateway_bench.py` (In-Process-ASGI-Client mit deterministischem Mock-Upstream — nur Framework- und Pipeline-Overhead; echte Modell- und Netzwerklatenz ist nicht enthalten). Umgebung: Apple M2, 8 CPUs, macOS 27.3 arm64, CPython 3.12.4, 150 Iterationen nach 20 Aufwärmläufen, Repository-`config.yaml` mit SQLite-Audit-Persistenz und deaktiviertem Rate Limiting.

| Modus | p50 (ms) | p95 (ms) | p99 (ms) | Anfragen/s |
| --- | ---: | ---: | ---: | ---: |
| `baseline_pass_through` | 0,064 | 0,100 | 0,316 | 6114,87 |
| `full_compliance` | 1,469 | 1,627 | 1,907 | 671,90 |
| `streaming` | 1,653 | 1,803 | 1,898 | 598,27 |

Vollständige Methode, Mittel-/Min-/Max-Werte und Reproduktion: [docs/benchmarks.md](docs/benchmarks.md). Werte schwanken je nach Maschinenlast und Hardware.

---

## Dokumentation

| Dokument | Inhalt |
| --- | --- |
| [Dokumentationsseite](https://miladsaraf.github.io/enterprise-ai-compliance-harness/) | Veröffentlichte MkDocs-Material-Seite (GitHub Pages) |
| [Architektur](docs/architecture.md) | Anfragefluss, Komponenten, Datenmodell, Betriebsmodi |
| [EU-KI-Verordnung-Zuordnung](docs/eu-ai-act-mapping.md) | Art. 5, 6(3), 14, 49, 50, Anhang III/IV und Fristen |
| [Sicherheit und RBAC](docs/security-and-rbac.md) | Auth-Modi, Rollen, Mandantentrennung, Rate Limits, Header, Härtung |
| [Richtlinie als Code](docs/policy-as-code.md) | PolicyBundle-Schema, Validierung, Diff, Simulator, Ausnahmen, Overrides |
| [Deployment](docs/deployment.md) | Lokal, Docker Compose, PostgreSQL, Kubernetes/Helm, GHCR-Sichtbarkeit, Observability |
| [SDK und CLI](docs/sdk-and-cli.md) | Python-SDK, CLI-Befehle, API-Überblick, Streaming-Beispiel |
| [Benchmarks](docs/benchmarks.md) | Methode, Hardware-Kontext und gemessener Overhead |
| [Runbook](docs/runbook.md) | Backup, Schlüsselrotation, Auditprüfung, Evidenzexport, Vorfallreaktion |

Projektmetadaten: [llms.txt](llms.txt), [CITATION.cff](CITATION.cff), [CHANGELOG.md](CHANGELOG.md), [SECURITY.md](SECURITY.md), [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

Weitere Sprachen: [English](README.md) · [Français](README.fr.md) · [Italiano](README.it.md) · [Español](README.es.md).

---

## Ehrliche Grenzen

| Bereich | Grenze |
| --- | --- |
| Risikoklassifikation | Deterministische Regex-/Schlüsselwortregeln sind technische Standardwerte, keine rechtliche Feststellung; Betreiber und Rechtsberatung müssen die Regeln je Anwendungsfall prüfen |
| Rechtswirkung | Das Harness liefert technische Durchsetzung und Nachweise, keine Rechtsberatung, Konformitätsbewertung, CE-Kennzeichnung, DPIA oder FRIA |
| PII-Erkennung | Hängt von `llm-pii-shield` ab; kann kontextabhängige oder neue Kennungen übersehen und zu viel redigieren; mit repräsentativen Daten testen |
| PII-Wiederherstellung | Stellt Platzhalter in Antworten wieder her; wenn Anwendungen Marker entfernen oder eigene Formate nutzen, die Wiederherstellung Ende-zu-Ende testen |
| Streaming | Compliance-Entscheidungen fallen vor dem Stream; RAG-Prüfungen im Streaming arbeiten wie konfiguriert auf dem zusammengesetzten Antwortpfad |
| Rate Limiting | Der standardmäßige In-Memory-Token-Bucket gilt pro Prozess; für mehrere Replikate ein gemeinsames Backend (z. B. Redis über die Limiter-Schnittstelle) nutzen |
| Audit-Kette | Die Hashkette erkennt Zeilenänderungen in einer Datenbank; sie verhindert nicht, dass ein Administrator die gesamte Datenbank löscht oder ersetzt. Exportierte Kettenköpfe oder Evidenzpakete extern verankern |
| Signaturschlüssel | HMAC-Signaturen schützen Manifest- und Ereignisintegrität nur, wenn `AIH_AUDIT_SIGNING_KEY` geheim bleibt und sorgfältig rotiert wird; eine Rotation beeinflusst die Prüfung älterer Pakete |
| CBOM | Echtes CycloneDX-Ergebnis erfordert `pqc-cbom-scan`; ohne das Paket enthält das Paket einen ausdrücklichen Nichtverfügbarkeitshinweis, kein Scan-Ergebnis |
| Mandanten | Die Trennung wird in API-Abfragen und Audit-Bereichen durchgesetzt; ein Datenbankadministrator kann weiterhin alle Zeilen sehen — bei Bedarf getrennte Datenbanken oder Schemas nutzen |
| Docker | Die Docker-CLI war auf der Entwicklungsmaschine nicht verfügbar; Image und Compose-Stack wurden lokal nicht ausgeführt; CI prüft YAML und der Release-Workflow baut und veröffentlicht das Image |
| Web-Konsole | Benötigt JavaScript; same-origin ohne externe Ressourcen; als Bedienerkonsole gedacht, nicht als Mehrbenutzer-Identitätsanbieter (nur API-Schlüssel) |
| Playground | `hf_space/` wird durch Unit-Tests der Handler geprüft; die gehostete Space-Oberfläche selbst wird aus diesem Repository nicht bereitgestellt oder visuell geprüft |
| Benchmarks | In-Process-ASGI-Werte messen Framework- und Pipeline-Overhead mit deterministischem Mock-Upstream; echte Modell- und Netzwerklatenz ist nicht enthalten |

---

## Lizenz

MIT — siehe [LICENSE](LICENSE).

> **Haftungsausschluss:** Diese Software ist eine technische Schicht für Durchsetzung und Nachweisführung. Sie ist keine Rechtsberatung, kein Rechtsgutachten und keine regulatorische Zertifizierung. Siehe [docs/eu-ai-act-mapping.md](docs/eu-ai-act-mapping.md) für Umfang und Grenzen.
