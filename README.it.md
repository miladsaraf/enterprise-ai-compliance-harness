[English](README.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | **[Italiano](README.it.md)** | [Español](README.es.md)

<p align="center">
  <img src="docs/assets/logo.svg" alt="Logo Enterprise AI Compliance Harness" width="460">
</p>

# Enterprise AI Compliance Harness

> **Prova la demo interattiva nel browser:** [Interactive Compliance Demo](https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/) — cinque scenari del regolamento IA, classificazione deterministica, confronto di redazione e ripristino PII e catena di audit SHA-256 con pulsante di manomissione. Senza installazione, account o server.

[![CI](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/ci.yml)
[![Release](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/release.yml/badge.svg)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/releases/latest)
[![Docs](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/docs.yml/badge.svg)](https://miladsaraf.github.io/enterprise-ai-compliance-harness/)
[![PyPI](https://img.shields.io/pypi/v/enterprise-ai-compliance-harness)](https://pypi.org/project/enterprise-ai-compliance-harness/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-1f3a5f.svg)](https://www.python.org/)
[![GHCR](https://img.shields.io/badge/GHCR-ghcr.io%2Fmiladsaraf%2Fenterprise--ai--compliance--harness-2496ed?logo=github)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/pkgs/container/enterprise-ai-compliance-harness)

**Gateway self-hosted per l'applicazione e la prova del regolamento europeo sull'IA (regolamento (UE) 2024/1689) e del GDPR in fase di esecuzione.**

L'harness si colloca davanti a qualsiasi endpoint di modello compatibile OpenAI e applica gli obblighi del regolamento IA nel percorso della richiesta: blocco delle pratiche vietate, approvazione umana per gli usi ad alto rischio, redazione reversibile dei dati personali, controllo di ancoraggio RAG, governance degli strumenti, informativa di trasparenza, streaming e registro di audit concatenato con hash e a prova di manomissione. I team di conformità ottengono controlli a runtime e pacchetti di evidenza firmati; la valutazione giuridica resta affidata a consulenti qualificati.

> **Avvertenza:** Questo software è un livello tecnico di applicazione e prova. **Non** è consulenza legale, parere legale né certificazione regolamentare. Le regole di rischio, le finalità, le politiche degli strumenti e le informative in `config.yaml` sono valori tecnici predefiniti configurabili. I consulenti legali qualificati restano responsabili delle valutazioni di conformità, delle decisioni DPIA e delle comunicazioni regolatorie.

---

## Avvio rapido

```bash
# Installazione (versione PyPI)
pip install enterprise-ai-compliance-harness

# Facoltativo: installa tutti gli adattatori dell'ecosistema (PII, RAG, HITL, PQC, edge)
pip install "enterprise-ai-compliance-harness[all]"

# Demo con un solo comando, senza chiavi: upstream simulato offline e dati di esempio
# Console: http://127.0.0.1:8080/console/  |  API: http://127.0.0.1:8080/api/v1/health
ai-harness demo

# Gateway di produzione (upstream compatibile OpenAI)
export OPENAI_API_KEY=sk-... UPSTREAM_BASE_URL=https://api.openai.com/v1
ai-harness --config config.yaml check-config
ai-harness --config config.yaml serve   # API :8080, console su /console/

# Docker Compose (app + PostgreSQL 16 + OpenTelemetry Collector + Jaeger)
cp .env.example .env && docker compose up --build

# SDK Python (client sincrono)
from compliance_harness import ComplianceGateway
with ComplianceGateway("http://127.0.0.1:8080") as gateway:
    reply = gateway.chat(
        [{"role": "user", "content": "Contatta max@example.com per la fattura 42."}],
        purpose_id="customer_support",
        locale="en",
    )
    print(reply["choices"][0]["message"]["content"], reply["compliance"]["risk_level"])

# Playground senza LLM (sorgente Hugging Face Space in hf_space/)
pip install -r hf_space/requirements.txt && python hf_space/app.py
```

Sviluppi da un checkout sorgente (solo contributori)? Vedi [CONTRIBUTING.md](CONTRIBUTING.md) per l'installazione modificabile (`uv pip install -e ".[all,dev]"`).

---

## A chi è rivolto?

| Pubblico | Vantaggi |
| --- | --- |
| Ingegneri piattaforma e IA | `base_url` compatibile OpenAI, demo con un comando, esempi SDK e framework, server MCP integrato e simulatore di policy |
| Team sicurezza e GRC | Blocco art. 5 a runtime, approvazione umana art. 14, redazione reversibile dei dati personali, audit concatenato, RoPA art. 30 GDPR, pacchetti di evidenza firmati, webhook firmati e immagini container firmate senza chiave |
| Architetti enterprise | Gateway self-hosted su SQLite o PostgreSQL, chart Helm, OpenTelemetry e Prometheus, pacchetti di policy versionati per banche, HR, sanità, supporto SaaS e GDPR minimale |

---

## Architettura

Client, console o SDK attraversano il middleware di sicurezza (autenticazione, RBAC, limite di frequenza, intestazioni di sicurezza), poi il classificatore deterministico dei rischi (art. 5 / allegato III / art. 50). Le pratiche vietate vengono bloccate con HTTP 403 e evento di audit; le richieste ad alto rischio passano dalla coda di approvazione umana (art. 14), quindi seguono redazione dei dati personali, chiamata al modello upstream (JSON o SSE), ripristino dei dati, controllo RAG, informativa di trasparenza, audit concatenato e metriche. Dettagli: [docs/architecture.md](docs/architecture.md). Documentazione completa: <https://miladsaraf.github.io/enterprise-ai-compliance-harness/>.

---

## Contenuto della v2.0.0

**Novità v2.0.0:** backend condiviso di rate limiting su Redis (`rate_limit.backend: redis`) per più repliche tramite un unico script Lua atomico; checkpoint di audit firmati (`GET /api/v1/audit/checkpoint`, `ai-harness audit checkpoint`, `ai-harness audit verify-checkpoint`) per ancorare esternamente la testa della catena e rilevare troncamenti o sostituzioni complete del database; registro persistente delle consegne webhook (`webhook_deliveries`, revisione Alembic `0002_webhook_deliveries`, `GET /api/v1/webhooks/deliveries`, `ai-harness webhooks list | retry-failed`) con contatore Prometheus; SDK Python completo sincrono e asincrono con streaming (`ComplianceGateway`, `AsyncComplianceGateway`); job CI PostgreSQL 16 e smoke Playwright Chromium; pacchetto visivo completo (console chiaro/scuro/mobile, simulatore, approvazioni, audit, playground valido/manomesso, terminale `cli-demo.svg`). Restano disponibili le funzioni v1.3.0: pannello esecutivo, parità su 5 lingue (DE/EN/FR/IT/ES), demo interattiva senza server su https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/, schema OpenAPI esportato (`docs/openapi.json`), client TypeScript (`clients/typescript/`) e SDK di plugin di regole. I comandi SDK e CLI (checkpoint, registro webhook, backend Redis) sono documentati in [docs/sdk-and-cli.md](docs/sdk-and-cli.md); procedure operative e cadenza dei checkpoint in [docs/runbook.md](docs/runbook.md). I pacchetti di policy settoriali sono in [`policies/`](policies/README.md) e gli esempi di integrazione in [`examples/`](examples/).

| Area | Capacità |
| --- | --- |
| Gateway | `POST /api/v1/chat/completions` (compatibile OpenAI, blocco `compliance` e intestazioni localizzate), vero streaming SSE `stream: true` con controlli preliminari e ripristino sicuro dei dati personali tra frammenti |
| Sicurezza | Chiavi API con hash (`ai-harness keys create/list/revoke`), confronto dei digest a tempo costante, ruoli `admin`/`reviewer`/`auditor`/`client`, `auth.mode: disabled \| required`, isolamento per tenant su audit, approvazioni, strumenti e report, limite di frequenza a token bucket, intestazioni di sicurezza; chiavi non valide o revocate vengono rifiutate anche con modalità di autenticazione disattivata |
| Policy come codice | YAML `PolicyBundle` versionato, validazione Pydantic, regole regex e parola chiave, regole per strumenti, override per tenant, eccezioni documentate art. 6(3); `policy validate \| diff \| hash`; simulazione a secco `POST /api/v1/policy/simulate` |
| Supervisione umana | Coda di approvazione persistente e per tenant (`/api/v1/approvals`), gate `agent-approval`, approvazione o rifiuto con ID del revisore e motivazione, metriche di latenza |
| Privacy | Redazione reversibile prima dell'inferenza e ripristino dopo (`llm-pii-shield`); contenuto di audit solo con hash per impostazione predefinita |
| Controllo RAG | Verifica di ancoraggio, citazioni e iniezione di istruzioni (`rag-grounding-gate`) |
| Governance strumenti | `POST /api/v1/tools/evaluate` restituisce `ALLOW`, `BLOCK` o `REQUIRE_APPROVAL`; gli argomenti sono redatti prima dell'archiviazione |
| Evidenza | Pacchetto di evidenza di conformità firmato (`GET /api/v1/reports/bundle`, `ai-harness report bundle/verify-bundle`): manifest, bozza allegato IV, registro art. 49, catena di audit con prova, CBOM, checklist FRIA, avvertenza; la verifica rifiuta file non elencati, voci duplicate, archivi sovradimensionati e path traversal |
| Audit | Catena di hash SHA-256 sicura in concorrenza con firme HMAC opzionali, isolamento per tenant, endpoint e CLI di verifica; un'interruzione del client a metà flusso registra un evento `stream_aborted` e mantiene valida la catena |
| Console | Console web europea senza build su `/console`: accesso, badge ruolo e tenant, simulatore di policy con **scenari di esempio** con un clic, filtri e scheda di approvazione, decisioni, scheda audit ed evidenza, DE/EN/FR/IT/ES, tema chiaro/scuro |
| Playground | Space Gradio autonomo in `hf_space/` (nessun LLM, nessuna chiave API): classificatore deterministico del regolamento IA con scenari europei, anteprima di redazione in tempo reale, simulazione di policy e demo della catena di hash con pulsante di manomissione funzionante |
| Osservabilità | `/metrics` Prometheus (nessuna istruzione, dato personale o ID tenant nelle etichette), tracce OpenTelemetry, log JSON strutturati |
| Persistenza | SQLite (nessuna configurazione) o PostgreSQL 16 tramite SQLAlchemy asincrono e migrazioni Alembic |
| Distribuzione | Dockerfile multi-stadio, stack Compose (Postgres + OTel + Jaeger), chart Helm con contenitore non root in sola lettura, probe, HPA, PDB, Ingress, riferimenti a Secret |
| Catena di fornitura | CI (lint, tipi, test, validazione YAML/policy/Helm); workflow di release sui tag `v*` (sdist/wheel, SBOM SPDX, immagine GHCR con provenienza); workflow docs costruisce MkDocs in modalità strict e pubblica GitHub Pages |
| Documentazione | README in inglese, tedesco, francese, italiano e spagnolo, sito MkDocs Material, indice `llms.txt`, `CITATION.cff`, modelli di contribuzione e Dependabot |

---

## Pacchetti dell'ecosistema integrati

Cinque pacchetti complementari sono extra opzionali (`pii`, `rag`, `hitl`, `pqc`, `edge`, `all`, `postgres`, `docs`). Ogni adattatore si attiva in `config.yaml`, riporta la versione su `/api/v1/health` e segue `fail_mode: closed | open`.

| Pacchetto | Extra | Ruolo nell'harness |
| --- | --- | --- |
| `llm-pii-shield` | `pii` | Rilevamento e redazione reversibili prima dell'inferenza, ripristino dopo |
| `rag-grounding-gate` | `rag` | Punteggio di ancoraggio, controllo di citazioni e iniezione di istruzioni per risposte RAG |
| `agent-approval` | `hitl` | Gate human-in-the-loop e ponte su file dietro la coda di approvazione |
| `pqc-cbom-scan` | `pqc` | Scansione di crittografia post-quantistica resa come CBOM CycloneDX in report e pacchetti di evidenza |
| `llm-edge-runtime` | `edge` | Adattatore runtime edge sensibile al budget per le decisioni di routing |

---

## Playground interattivo e console web

**Hugging Face Space (`hf_space/`)** — app Gradio autonoma, pronta per il deploy senza provider di modello né chiave API:

- Classificatore deterministico del regolamento IA con scenari precaricati: social scoring vietato (art. 5), selezione candidati e scoring creditizio bancario (allegato III), chatbot cliente con dati personali, divulgazione di contenuti sintetici (art. 50).
- Anteprima di redazione in tempo reale con `llm-pii-shield` se installato, altrimenti messaggio di stato onesto.
- Simulazione di policy e catena di audit con hash SHA-256 con **Verifica catena**, **Manometti voce #2** (mostra la sequenza esatta violata) e **Ripristina catena**.

**Console web (`/console/`)** — servita sulla stessa origine senza fase di build né richieste CDN esterne:

- **Accesso e contesto:** accesso opzionale con chiave API (chiave in `sessionStorage`), ruolo e tenant visibili quando l'autenticazione è attiva.
- **Panoramica e finalità:** stato di salute, stato adattatori, versione della policy, registro art. 49.
- **Simulatore di policy:** carica uno scenario di esempio con un clic, poi classifica, mostra la redazione e le decisioni art. 14/50 senza chiamare il modello.
- **Approvazioni:** filtra per stato e livello di rischio, apri la scheda di dettaglio, approva o rifiuta con motivazione.
- **Audit ed evidenza:** verifica la catena di audit, carica un'istantanea `/metrics`, scarica il pacchetto di evidenza firmato in ZIP.
- **Lingue e tema:** DE/EN/FR/IT/ES con test automatici di parità delle chiavi di traduzione, modalità chiara e scura.

---

## Benchmark

Misurati localmente con `benchmarks/run_gateway_bench.py` (client ASGI in-process con upstream simulato deterministico — solo overhead di framework e pipeline; esclusa la latenza reale di modello e rete). Contesto: Apple M2, 8 CPU, macOS 27.3 arm64, CPython 3.12.4, 150 iterazioni dopo 20 di riscaldamento, `config.yaml` del repository con persistenza audit SQLite e limite di frequenza disattivato.

| Modalità | p50 (ms) | p95 (ms) | p99 (ms) | Richieste/s |
| --- | ---: | ---: | ---: | ---: |
| `baseline_pass_through` | 0,064 | 0,100 | 0,316 | 6114,87 |
| `full_compliance` | 1,469 | 1,627 | 1,907 | 671,90 |
| `streaming` | 1,653 | 1,803 | 1,898 | 598,27 |

Metodo completo, valori medi/min/max e riproduzione: [docs/benchmarks.md](docs/benchmarks.md). I valori variano con il carico della macchina e l'hardware.

---

## Documentazione

| Documento | Contenuto |
| --- | --- |
| [Sito di documentazione](https://miladsaraf.github.io/enterprise-ai-compliance-harness/) | Sito MkDocs Material pubblicato (GitHub Pages) |
| [Architettura](docs/architecture.md) | Flusso delle richieste, componenti, modello dati, modalità di deploy |
| [Mappatura regolamento IA](docs/eu-ai-act-mapping.md) | Art. 5, 6(3), 14, 49, 50, allegati III/IV e scadenze |
| [Sicurezza e RBAC](docs/security-and-rbac.md) | Modalità di autenticazione, ruoli, isolamento tenant, limiti di frequenza, intestazioni, hardening |
| [Policy come codice](docs/policy-as-code.md) | Schema PolicyBundle, validazione, diff, simulatore, eccezioni, override |
| [Deploy](docs/deployment.md) | Locale, Docker Compose, PostgreSQL, Kubernetes/Helm, visibilità GHCR, osservabilità |
| [SDK e CLI](docs/sdk-and-cli.md) | SDK Python, comandi CLI, panoramica API, esempio di streaming |
| [Benchmark](docs/benchmarks.md) | Metodo, contesto hardware e overhead misurato |
| [Runbook](docs/runbook.md) | Backup, rotazione chiavi, verifica audit, export evidenza, risposta a incidenti |

Metadati del progetto: [llms.txt](llms.txt), [CITATION.cff](CITATION.cff), [CHANGELOG.md](CHANGELOG.md), [SECURITY.md](SECURITY.md), [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

Altre lingue: [English](README.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Español](README.es.md).

---

## Limiti dichiarati

| Area | Limite |
| --- | --- |
| Classificazione del rischio | Le regole deterministiche regex e parola chiave sono valori tecnici configurabili, non una qualificazione giuridica; l'operatore e i consulenti devono validare le regole per ogni caso d'uso |
| Effetto giuridico | L'harness fornisce applicazione tecnica e prove, non consulenza legale, valutazione di conformità, marcatura CE, DPIA o FRIA |
| Rilevamento dati personali | Dipende da `llm-pii-shield`; può mancare identificativi contestuali o nuovi e redigere troppo; testare su dati rappresentativi |
| Ripristino | Ripristina i segnaposto nelle risposte; se un'applicazione rimuove i marcatori o usa formati personalizzati non supportati, testare il ripristino end-to-end |
| Streaming | Le decisioni di conformità avvengono prima del flusso; i controlli RAG in streaming operano sul percorso di risposta assemblata come configurato |
| Limite di frequenza | Il token bucket in memoria predefinito è per processo; usare un backend condiviso (ad esempio Redis tramite l'interfaccia del limiter) per quote multi-réplica |
| Catena di audit | La concatenazione con hash rileva modifiche alle righe nel database; non impedisce a un amministratore di eliminare o sostituire l'intero database. Ancorare esternamente le teste di catena esportate o i pacchetti di evidenza |
| Chiave di firma | Le firme HMAC proteggono l'integrità di manifest ed eventi solo se `AIH_AUDIT_SIGNING_KEY` resta segreto e viene ruotato con cura; la rotazione influisce sulla verifica dei pacchetti precedenti |
| CBOM | Un output CycloneDX reale richiede `pqc-cbom-scan`; senza, il pacchetto contiene una nota esplicita di indisponibilità, non un risultato di scansione |
| Tenant | L'isolamento è applicato nelle query API e nell'audit; un amministratore del database condiviso può comunque accedere a tutte le righe — usare database o schemi separati se necessario |
| Docker | La CLI Docker non era disponibile sulla macchina di sviluppo; immagine e stack Compose non sono stati eseguiti localmente; la CI valida lo YAML e il workflow di release costruisce e pubblica l'immagine |
| Console web | Richiede JavaScript; servita sulla stessa origine senza risorse esterne; pensata come console operatore, non come provider di identità multi-utente (solo chiavi API) |
| Playground | `hf_space/` è validato con unit test dei gestori; l'interfaccia dello Space ospitato non è distribuita né verificata visivamente da questo repository |
| Benchmark | I valori ASGI in-process misurano l'overhead di framework e pipeline con un upstream simulato deterministico; esclusa la latenza reale di modello e rete |

---

## Licenza

MIT — vedi [LICENSE](LICENSE).

> **Avvertenza:** Questo software è un livello tecnico di applicazione e prova. Non è consulenza legale, parere legale né certificazione regolamentare. Vedi [docs/eu-ai-act-mapping.md](docs/eu-ai-act-mapping.md) per ambito e limiti.
