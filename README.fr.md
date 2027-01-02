[English](README.md) | [Deutsch](README.de.md) | **[Français](README.fr.md)** | [Italiano](README.it.md) | [Español](README.es.md)

<p align="center">
  <img src="docs/assets/logo.svg" alt="Logo Enterprise AI Compliance Harness" width="460">
</p>

# Enterprise AI Compliance Harness

> **Essayez la démo interactive dans votre navigateur :** [Interactive Compliance Demo](https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/) — cinq scénarios du règlement sur l'IA, classification déterministe, comparaison de pseudonymisation et de restauration PII, et chaîne d'audit SHA-256 avec bouton de falsification. Sans installation, sans compte et sans serveur.

[![CI](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/ci.yml)
[![Release](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/release.yml/badge.svg)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/releases/latest)
[![Docs](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/docs.yml/badge.svg)](https://miladsaraf.github.io/enterprise-ai-compliance-harness/)
[![PyPI](https://img.shields.io/pypi/v/enterprise-ai-compliance-harness)](https://pypi.org/project/enterprise-ai-compliance-harness/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-1f3a5f.svg)](https://www.python.org/)
[![GHCR](https://img.shields.io/badge/GHCR-ghcr.io%2Fmiladsaraf%2Fenterprise--ai--compliance--harness-2496ed?logo=github)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/pkgs/container/enterprise-ai-compliance-harness)

**Passerelle auto-hébergée d'application et de preuve pour le règlement européen sur l'IA (règlement (UE) 2024/1689) et le RGPD à l'exécution.**

Le harness se place devant tout point de terminaison de modèle compatible OpenAI et applique les obligations du règlement sur l'IA dans le chemin de la requête : blocage des pratiques interdites, validation humaine pour les usages à haut risque, pseudonymisation réversible des données personnelles, contrôle de l'ancrage RAG, gouvernance des appels d'outils, information de transparence, streaming et journal d'audit chaîné par hachage et infalsifiable. Les équipes conformité disposent de contrôles à l'exécution et de dossiers de preuves signés ; l'évaluation juridique reste du ressort de conseils qualifiés.

> **Avertissement :** Ce logiciel est une couche technique d'application et de preuve. Il ne constitue **pas** un conseil juridique, une opinion juridique ni une certification réglementaire. Les règles de risque, finalités, politiques d'outils et mentions dans `config.yaml` sont des valeurs techniques par défaut configurables. Des conseils juridiques qualifiés restent responsables des évaluations de conformité, des décisions d'AIPD et des déclarations réglementaires.

---

## Démarrage rapide

```bash
# Installation (version PyPI)
pip install enterprise-ai-compliance-harness

# Optionnel : installer tous les adaptateurs de l'écosystème (PII, RAG, HITL, PQC, edge)
pip install "enterprise-ai-compliance-harness[all]"

# Démo en une commande, sans clé API : amont simulé hors ligne et données d'exemple
# Console : http://127.0.0.1:8080/console/  |  API : http://127.0.0.1:8080/api/v1/health
ai-harness demo

# Passerelle de production (amont compatible OpenAI)
export OPENAI_API_KEY=sk-... UPSTREAM_BASE_URL=https://api.openai.com/v1
ai-harness --config config.yaml check-config
ai-harness --config config.yaml serve   # API :8080, console sur /console/

# Docker Compose (application + PostgreSQL 16 + OpenTelemetry Collector + Jaeger)
cp .env.example .env && docker compose up --build

# SDK Python (client synchrone)
from compliance_harness import ComplianceGateway
with ComplianceGateway("http://127.0.0.1:8080") as gateway:
    reply = gateway.chat(
        [{"role": "user", "content": "Contactez max@example.com pour la facture 42."}],
        purpose_id="customer_support",
        locale="fr",
    )
    print(reply["choices"][0]["message"]["content"], reply["compliance"]["risk_level"])

# Playground sans LLM (source Hugging Face Space dans hf_space/)
pip install -r hf_space/requirements.txt && python hf_space/app.py
```

Vous développez depuis un dépôt source (contributeurs uniquement) ? Voir [CONTRIBUTING.md](CONTRIBUTING.md) pour l'installation éditable (`uv pip install -e ".[all,dev]"`).

---

## À qui s'adresse ce projet ?

| Public | Bénéfices |
| --- | --- |
| Ingénieurs plateforme et IA | `base_url` compatible OpenAI, démo en une commande, exemples SDK et frameworks, serveur MCP intégré et simulateur de politique |
| Équipes sécurité et GRC | Blocage art. 5 à l'exécution, validation humaine art. 14, pseudonymisation réversible, audit chaîné, RoPA art. 30 RGPD, dossiers de preuves signés, webhooks signés et images conteneur signées sans clé |
| Architectes d'entreprise | Passerelle auto-hébergée sur SQLite ou PostgreSQL, chart Helm, OpenTelemetry et Prometheus, lots de politiques versionnés pour la banque, les RH, la santé, le support SaaS et un socle RGPD minimal |

---

## Architecture

Le client, la console ou le SDK traversent le middleware de sécurité (authentification, RBAC, limitation de débit, en-têtes de sécurité), puis le classificateur déterministe des risques (art. 5 / annexe III / art. 50). Les pratiques interdites sont bloquées avec HTTP 403 et un événement d'audit ; les requêtes à haut risque passent par la file de validation humaine (art. 14), puis suivent la pseudonymisation, l'appel au modèle en amont (JSON ou SSE), la restauration des données personnelles, le contrôle RAG, l'information de transparence, l'audit chaîné et les métriques. Détails : [docs/architecture.md](docs/architecture.md). Documentation complète : <https://miladsaraf.github.io/enterprise-ai-compliance-harness/>.

---

## Contenu de la v2.0.0

**Nouveau dans la v2.0.0 :** backend de limitation de débit Redis partagé (`rate_limit.backend: redis`) pour plusieurs réplicas via un script Lua atomique ; checkpoints d'audit signés (`GET /api/v1/audit/checkpoint`, `ai-harness audit checkpoint`, `ai-harness audit verify-checkpoint`) pour ancrer la tête de chaîne hors de la base et détecter troncature ou remplacement complet ; journal persistant des livraisons de webhooks (`webhook_deliveries`, révision Alembic `0002_webhook_deliveries`, `GET /api/v1/webhooks/deliveries`, `ai-harness webhooks list | retry-failed`) avec compteur Prometheus ; SDK Python complet synchrone et asynchrone avec streaming (`ComplianceGateway`, `AsyncComplianceGateway`) ; jobs CI PostgreSQL 16 et smoke Playwright Chromium ; pack visuel complet (console clair/sombre/mobile, simulateur, validations, audit, playground valide/altéré, terminal `cli-demo.svg`). Les fonctions v1.3.0 restent disponibles : tableau de bord exécutif, parité 5 langues (DE/EN/FR/IT/ES), démo interactive sans serveur sur https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/, schéma OpenAPI exporté (`docs/openapi.json`), client TypeScript (`clients/typescript/`) et SDK de plugins de règles. Les commandes SDK et CLI (checkpoints, journal des webhooks, backend Redis) sont documentées dans [docs/sdk-and-cli.md](docs/sdk-and-cli.md) ; les procédures et la cadence des checkpoints dans [docs/runbook.md](docs/runbook.md). Les lots de politiques sectoriels se trouvent dans [`policies/`](policies/README.md) et les exemples d'intégration dans [`examples/`](examples/).

| Domaine | Capacité |
| --- | --- |
| Passerelle | `POST /api/v1/chat/completions` (compatible OpenAI, bloc `compliance` et en-têtes localisés), vrai streaming SSE `stream: true` avec contrôles préalables et restauration des données personnelles sûre face aux fragments |
| Sécurité | Clés API hachées (`ai-harness keys create/list/revoke`), comparaison de condensats en temps constant, rôles `admin`/`reviewer`/`auditor`/`client`, `auth.mode: disabled \| required`, isolation par locataire pour l'audit, les validations, les outils et les rapports, limitation de débit par jeton, en-têtes de sécurité ; une clé invalide ou révoquée est refusée même lorsque le mode d'authentification est désactivé |
| Politique comme code | YAML `PolicyBundle` versionné, validation Pydantic, règles par expressions régulières et mots-clés, règles d'outils, surcharges par locataire, exceptions documentées art. 6(3) ; `policy validate \| diff \| hash` ; simulation à blanc `POST /api/v1/policy/simulate` |
| Supervision humaine | File de validation persistante et cloisonnée par locataire (`/api/v1/approvals`), passerelle `agent-approval`, approbation ou refus avec identifiant du valideur et justification, métriques de délai |
| Vie privée | Pseudonymisation réversible avant l'inférence et restauration après (`llm-pii-shield`) ; contenu d'audit réduit aux hachages par défaut |
| Contrôle RAG | Vérification de l'ancrage, des citations et de l'injection de consignes (`rag-grounding-gate`) |
| Gouvernance des outils | `POST /api/v1/tools/evaluate` renvoie `ALLOW`, `BLOCK` ou `REQUIRE_APPROVAL` ; les arguments sont pseudonymisés avant stockage |
| Preuves | Dossier de preuves de conformité signé (`GET /api/v1/reports/bundle`, `ai-harness report bundle/verify-bundle`) : manifeste, projet d'annexe IV, registre art. 49, chaîne d'audit et preuve, CBOM, liste FRIA, avertissement ; la vérification rejette les fichiers non listés, les entrées en double, les archives surdimensionnées et la traversée de chemins |
| Audit | Chaîne de hachage SHA-256 sûre en concurrence avec signatures HMAC optionnelles, cloisonnement par locataire, point de terminaison et CLI de vérification ; une coupure client en cours de flux écrit un événement `stream_aborted` et garde la chaîne valide |
| Console | Console web européenne sans build sur `/console` : connexion, badge rôle et locataire, simulateur de politique avec **scénarios d'exemple** en un clic, filtres et fiche de validation, approbation ou refus, onglet audit et preuves, DE/EN/FR/IT/ES, thème clair/sombre |
| Playground | Space Gradio autonome dans `hf_space/` (aucun LLM, aucune clé API) : classificateur déterministe du règlement IA avec scénarios européens, aperçu de pseudonymisation en direct, simulation de politique et démonstration de chaîne de hachage avec bouton de falsification fonctionnel |
| Observabilité | `/metrics` Prometheus (aucune invite, donnée personnelle ou identifiant de locataire dans les étiquettes), traces OpenTelemetry, journaux JSON structurés |
| Persistance | SQLite (sans configuration) ou PostgreSQL 16 via SQLAlchemy asynchrone et migrations Alembic |
| Déploiement | Dockerfile multi-étapes, pile Compose (Postgres + OTel + Jaeger), chart Helm avec conteneur non root en lecture seule, sondes, HPA, PDB, Ingress, références de Secret |
| Chaîne d'approvisionnement | CI (lint, types, tests, validation YAML/politique/Helm) ; workflow de release sur les tags `v*` (sdist/wheel, SBOM SPDX, image GHCR avec provenance) ; workflow docs construit MkDocs en mode strict et publie GitHub Pages |
| Documentation | README en anglais, allemand, français, italien et espagnol, site MkDocs Material, index `llms.txt`, `CITATION.cff`, modèles de contribution et Dependabot |

---

## Paquets de l'écosystème intégrés

Cinq paquets complémentaires sont des extras optionnels (`pii`, `rag`, `hitl`, `pqc`, `edge`, `all`, `postgres`, `docs`). Chaque adaptateur s'active dans `config.yaml`, publie sa version sur `/api/v1/health` et suit `fail_mode: closed | open`.

| Paquet | Extra | Rôle dans le harness |
| --- | --- | --- |
| `llm-pii-shield` | `pii` | Détection et pseudonymisation réversibles avant l'inférence, restauration après |
| `rag-grounding-gate` | `rag` | Score d'ancrage, contrôle des citations et de l'injection de consignes pour les réponses RAG |
| `agent-approval` | `hitl` | Passerelle humaine et pont fichier derrière la file de validation |
| `pqc-cbom-scan` | `pqc` | Analyse de cryptographie post-quantique rendue en CBOM CycloneDX dans les rapports et dossiers de preuves |
| `llm-edge-runtime` | `edge` | Adaptateur d'exécution edge et conscient du budget pour les décisions de routage |

---

## Playground interactif et console web

**Hugging Face Space (`hf_space/`)** — application Gradio autonome, prête à déployer sans fournisseur de modèle ni clé API :

- Classificateur déterministe du règlement IA avec scénarios préchargés : notation sociale interdite (art. 5), présélection de candidats et évaluation de solvabilité bancaire (annexe III), chatbot client avec données personnelles, divulgation de contenu synthétique (art. 50).
- Aperçu de pseudonymisation en direct avec `llm-pii-shield` s'il est installé, sinon message d'état honnête.
- Simulation de politique et chaîne d'audit hachée SHA-256 avec **Vérifier la chaîne**, **Falsifier l'entrée n° 2** (affiche la séquence exacte cassée) et **Réinitialiser la chaîne**.

**Console web (`/console/`)** — servie sur la même origine sans étape de build ni requête CDN externe :

- **Connexion et contexte :** connexion optionnelle par clé API (clé conservée dans `sessionStorage`), rôle et locataire visibles lorsque l'authentification est active.
- **Vue d'ensemble et finalités :** état de santé, état des adaptateurs, version de politique, registre art. 49.
- **Simulateur de politique :** charger un scénario d'exemple en un clic, puis classifier, prévisualiser la pseudonymisation et obtenir les décisions art. 14/50 sans appel au modèle.
- **Validations :** filtrer par statut et niveau de risque, ouvrir une fiche détaillée, approuver ou refuser avec justification.
- **Audit et preuves :** vérifier la chaîne d'audit, charger un instantané `/metrics`, télécharger le dossier de preuves signé au format ZIP.
- **Langues et thème :** DE/EN/FR/IT/ES avec tests automatiques de parité des clés de traduction, mode clair et sombre.

---

## Benchmarks

Mesurés localement avec `benchmarks/run_gateway_bench.py` (client ASGI en processus avec un amont simulé déterministe — surcoût du cadre et du pipeline uniquement ; la latence réelle du modèle et du réseau est exclue). Contexte : Apple M2, 8 CPU, macOS 27.3 arm64, CPython 3.12.4, 150 itérations après 20 échauffements, `config.yaml` du dépôt avec persistance d'audit SQLite et limitation de débit désactivée.

| Mode | p50 (ms) | p95 (ms) | p99 (ms) | Requêtes/s |
| --- | ---: | ---: | ---: | ---: |
| `baseline_pass_through` | 0,064 | 0,100 | 0,316 | 6114,87 |
| `full_compliance` | 1,469 | 1,627 | 1,907 | 671,90 |
| `streaming` | 1,653 | 1,803 | 1,898 | 598,27 |

Méthode complète, moyennes/min/max et reproduction : [docs/benchmarks.md](docs/benchmarks.md). Les valeurs varient selon la charge de la machine et le matériel.

---

## Documentation

| Document | Contenu |
| --- | --- |
| [Site de documentation](https://miladsaraf.github.io/enterprise-ai-compliance-harness/) | Site MkDocs Material publié (GitHub Pages) |
| [Architecture](docs/architecture.md) | Flux des requêtes, composants, modèle de données, modes de déploiement |
| [Correspondance règlement IA](docs/eu-ai-act-mapping.md) | Art. 5, 6(3), 14, 49, 50, annexes III/IV et échéances |
| [Sécurité et RBAC](docs/security-and-rbac.md) | Modes d'authentification, rôles, isolation par locataire, limites de débit, en-têtes, durcissement |
| [Politique comme code](docs/policy-as-code.md) | Schéma PolicyBundle, validation, diff, simulateur, exceptions, surcharges |
| [Déploiement](docs/deployment.md) | Local, Docker Compose, PostgreSQL, Kubernetes/Helm, visibilité GHCR, observabilité |
| [SDK et CLI](docs/sdk-and-cli.md) | SDK Python, commandes CLI, aperçu de l'API, exemple de streaming |
| [Benchmarks](docs/benchmarks.md) | Méthode, contexte matériel et surcoût mesuré |
| [Runbook](docs/runbook.md) | Sauvegarde, rotation des clés, vérification d'audit, export de preuves, réponse aux incidents |

Métadonnées du projet : [llms.txt](llms.txt), [CITATION.cff](CITATION.cff), [CHANGELOG.md](CHANGELOG.md), [SECURITY.md](SECURITY.md), [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

Autres langues : [English](README.md) · [Deutsch](README.de.md) · [Italiano](README.it.md) · [Español](README.es.md).

---

## Limites honnêtes

| Domaine | Limite |
| --- | --- |
| Classification des risques | Les règles déterministes par expressions régulières et mots-clés sont des valeurs techniques configurables, pas une qualification juridique ; l'exploitant et ses conseils doivent valider les règles pour chaque cas d'usage |
| Effet juridique | Le harness fournit application technique et preuves, pas un conseil juridique, une évaluation de conformité, un marquage CE, une AIPD ou une FRIA |
| Détection de données personnelles | Dépend de `llm-pii-shield` ; peut manquer des identifiants contextuels ou nouveaux et pseudonymiser à l'excès ; tester sur des données représentatives |
| Restauration | Restaure les espaces réservés dans les réponses ; si une application supprime les marqueurs ou utilise des formats personnalisés non pris en charge, tester la restauration de bout en bout |
| Streaming | Les décisions de conformité ont lieu avant le flux ; les contrôles RAG en streaming s'appliquent au chemin de réponse assemblé selon la configuration |
| Limitation de débit | Le seau à jetons en mémoire par défaut est propre à chaque processus ; utiliser un stockage partagé (par exemple Redis via l'interface du limiteur) pour des quotas multi-réplicas |
| Chaîne d'audit | Le chaînage par hachage détecte les modifications de lignes dans une base ; il n'empêche pas un administrateur de supprimer ou remplacer toute la base. Ancrer en externe les têtes de chaîne exportées ou les dossiers de preuves |
| Clé de signature | Les signatures HMAC protègent l'intégrité du manifeste et des événements uniquement si `AIH_AUDIT_SIGNING_KEY` reste secret et est tourné avec soin ; une rotation affecte la vérification des anciens dossiers |
| CBOM | Une sortie CycloneDX réelle exige `pqc-cbom-scan` ; sans lui, le dossier contient une note explicite d'indisponibilité, pas un résultat d'analyse |
| Locataires | L'isolation est appliquée dans les requêtes API et l'audit ; un administrateur de base partagée peut toujours accéder à toutes les lignes — utiliser des bases ou schémas séparés si nécessaire |
| Docker | La CLI Docker n'était pas disponible sur la machine de développement ; l'image et la pile Compose n'ont pas été exécutées localement ; la CI valide le YAML et le workflow de release construit et publie l'image |
| Console web | Nécessite JavaScript ; servie sur la même origine sans ressources externes ; conçue comme console opérateur, pas comme fournisseur d'identité multi-utilisateur (clés API uniquement) |
| Playground | `hf_space/` est validé par des tests unitaires de ses gestionnaires ; l'interface du Space hébergé n'est pas déployée ni vérifiée visuellement depuis ce dépôt |
| Benchmarks | Les valeurs ASGI en processus mesurent le surcoût du cadre et du pipeline avec un amont simulé déterministe ; la latence réelle du modèle et du réseau est exclue |

---

## Licence

MIT — voir [LICENSE](LICENSE).

> **Avertissement :** Ce logiciel est une couche technique d'application et de preuve. Il ne constitue pas un conseil juridique, une opinion juridique ni une certification réglementaire. Voir [docs/eu-ai-act-mapping.md](docs/eu-ai-act-mapping.md) pour le périmètre et les limites.
