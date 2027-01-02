[English](README.md) | [Deutsch](README.de.md) | [Français](README.fr.md) | [Italiano](README.it.md) | **[Español](README.es.md)**

<p align="center">
  <img src="docs/assets/logo.svg" alt="Logotipo de Enterprise AI Compliance Harness" width="460">
</p>

# Enterprise AI Compliance Harness

> **Prueba la demo interactiva en tu navegador:** [Interactive Compliance Demo](https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/) — cinco escenarios del Reglamento de IA, clasificación determinista, comparación de redacción y restauración de PII y cadena de auditoría SHA-256 con botón de alteración. Sin instalación, cuenta ni servidor.

[![CI](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/ci.yml)
[![Release](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/release.yml/badge.svg)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/releases/latest)
[![Docs](https://github.com/miladsaraf/enterprise-ai-compliance-harness/actions/workflows/docs.yml/badge.svg)](https://miladsaraf.github.io/enterprise-ai-compliance-harness/)
[![PyPI](https://img.shields.io/pypi/v/enterprise-ai-compliance-harness)](https://pypi.org/project/enterprise-ai-compliance-harness/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-1f3a5f.svg)](https://www.python.org/)
[![GHCR](https://img.shields.io/badge/GHCR-ghcr.io%2Fmiladsaraf%2Fenterprise--ai--compliance--harness-2496ed?logo=github)](https://github.com/miladsaraf/enterprise-ai-compliance-harness/pkgs/container/enterprise-ai-compliance-harness)

**Pasarela autoalojada de aplicación y evidencia del Reglamento Europeo de IA (Reglamento (UE) 2024/1689) y del RGPD en tiempo de ejecución.**

El harness se sitúa delante de cualquier endpoint de modelo compatible con OpenAI y aplica las obligaciones del Reglamento de IA en la ruta de la petición: bloqueo de prácticas prohibidas, aprobación humana para usos de alto riesgo, redacción reversible de datos personales, control de anclaje RAG, gobernanza de herramientas, avisos de transparencia, streaming y un registro de auditoría encadenado por hash e infalsificable. Los equipos de cumplimiento obtienen controles en ejecución y paquetes de evidencia firmados; la evaluación jurídica sigue correspondiendo a asesores cualificados.

> **Aviso legal:** Este software es una capa técnica de aplicación y evidencia. **No** es asesoramiento jurídico, dictamen legal ni certificación regulatoria. Las reglas de riesgo, finalidades, políticas de herramientas y avisos de `config.yaml` son valores técnicos predeterminados configurables. Los asesores jurídicos cualificados siguen siendo responsables de las evaluaciones de conformidad, las decisiones de DPIA y las declaraciones regulatorias.

---

## Inicio rápido

```bash
# Instalación (versión PyPI)
pip install enterprise-ai-compliance-harness

# Opcional: instalar todos los adaptadores del ecosistema (PII, RAG, HITL, PQC, edge)
pip install "enterprise-ai-compliance-harness[all]"

# Demostración con un solo comando, sin claves: upstream simulado sin conexión y datos de ejemplo
# Consola: http://127.0.0.1:8080/console/  |  API: http://127.0.0.1:8080/api/v1/health
ai-harness demo

# Pasarela de producción (upstream compatible con OpenAI)
export OPENAI_API_KEY=sk-... UPSTREAM_BASE_URL=https://api.openai.com/v1
ai-harness --config config.yaml check-config
ai-harness --config config.yaml serve   # API :8080, consola en /console/

# Docker Compose (aplicación + PostgreSQL 16 + OpenTelemetry Collector + Jaeger)
cp .env.example .env && docker compose up --build

# SDK de Python (cliente síncrono)
from compliance_harness import ComplianceGateway
with ComplianceGateway("http://127.0.0.1:8080") as gateway:
    reply = gateway.chat(
        [{"role": "user", "content": "Contacta con max@example.com sobre la factura 42."}],
        purpose_id="customer_support",
        locale="en",
    )
    print(reply["choices"][0]["message"]["content"], reply["compliance"]["risk_level"])

# Playground sin LLM (código fuente del Hugging Face Space en hf_space/)
pip install -r hf_space/requirements.txt && python hf_space/app.py
```

¿Desarrollas desde un checkout de código fuente (solo colaboradores)? Consulta [CONTRIBUTING.md](CONTRIBUTING.md) para la instalación editable (`uv pip install -e ".[all,dev]"`).

---

## ¿Para quién es esta herramienta?

| Público | Qué obtiene |
| --- | --- |
| Ingenieros de plataforma e IA | `base_url` compatible con OpenAI, demostración con un comando, ejemplos de SDK y frameworks, servidor MCP integrado y simulador de políticas |
| Equipos de seguridad y GRC | Bloqueo del art. 5 en ejecución, aprobación humana del art. 14, redacción reversible de datos personales, auditoría encadenada, RoPA del art. 30 del RGPD, paquetes de evidencia firmados, webhooks firmados e imágenes de contenedor firmadas sin clave |
| Arquitectos de empresa | Pasarela autoalojada sobre SQLite o PostgreSQL, chart de Helm, OpenTelemetry y Prometheus, paquetes de políticas versionados para banca, RR. HH., salud, soporte SaaS y RGPD mínimo |

---

## Arquitectura

El cliente, la consola o el SDK atraviesan el middleware de seguridad (autenticación, RBAC, límite de frecuencia, cabeceras de seguridad) y después el clasificador determinista de riesgos (art. 5 / anexo III / art. 50). Las prácticas prohibidas se bloquean con HTTP 403 y evento de auditoría; las peticiones de alto riesgo pasan por la cola de aprobación humana (art. 14), a continuación siguen la redacción de datos personales, la llamada al modelo upstream (JSON o SSE), la restauración de datos, el control RAG, el aviso de transparencia, la auditoría encadenada y las métricas. Detalles: [docs/architecture.md](docs/architecture.md). Documentación completa: <https://miladsaraf.github.io/enterprise-ai-compliance-harness/>.

---

## Contenido de la v2.0.0

**Novedades de la v2.0.0:** backend compartido de límite de velocidad en Redis (`rate_limit.backend: redis`) para varias réplicas mediante un único script Lua atómico; checkpoints de auditoría firmados (`GET /api/v1/audit/checkpoint`, `ai-harness audit checkpoint`, `ai-harness audit verify-checkpoint`) para anclar la cabeza de la cadena fuera de la base de datos y detectar truncamientos o sustituciones completas; registro persistente de entregas de webhooks (`webhook_deliveries`, revisión Alembic `0002_webhook_deliveries`, `GET /api/v1/webhooks/deliveries`, `ai-harness webhooks list | retry-failed`) con contador Prometheus; SDK de Python completo síncrono y asíncrono con streaming (`ComplianceGateway`, `AsyncComplianceGateway`); trabajos de CI con PostgreSQL 16 y smoke de Playwright Chromium; paquete visual completo (consola claro/oscuro/móvil, simulador, aprobaciones, auditoría, playground válido/alterado, terminal `cli-demo.svg`). Se mantienen las funciones de la v1.3.0: panel ejecutivo, paridad en 5 idiomas (DE/EN/FR/IT/ES), demo interactiva sin servidor en https://miladsaraf.github.io/enterprise-ai-compliance-harness/playground/, esquema OpenAPI exportado (`docs/openapi.json`), cliente TypeScript (`clients/typescript/`) y SDK de plugins de reglas. Los comandos de SDK y CLI (checkpoints, registro de webhooks, backend Redis) se documentan en [docs/sdk-and-cli.md](docs/sdk-and-cli.md); los procedimientos y la cadencia de checkpoints en [docs/runbook.md](docs/runbook.md). Los paquetes de políticas sectoriales están en [`policies/`](policies/README.md) y los ejemplos de integración en [`examples/`](examples/).

| Área | Capacidad |
| --- | --- |
| Pasarela | `POST /api/v1/chat/completions` (compatible con OpenAI, bloque `compliance` y cabeceras localizadas), streaming SSE real `stream: true` con controles previos y restauración segura de datos personales entre fragmentos |
| Seguridad | Claves API con hash (`ai-harness keys create/list/revoke`), comparación de resúmenes en tiempo constante, roles `admin`/`reviewer`/`auditor`/`client`, `auth.mode: disabled \| required`, aislamiento por inquilino en auditoría, aprobaciones, herramientas e informes, límite de frecuencia por cubo de fichas, cabeceras de seguridad; las claves no válidas o revocadas se rechazan incluso con el modo de autenticación desactivado |
| Política como código | YAML `PolicyBundle` versionado, validación Pydantic, reglas de expresiones regulares y palabras clave, reglas de herramientas, sobrescrituras por inquilino, excepciones documentadas art. 6(3); `policy validate \| diff \| hash`; simulación en seco `POST /api/v1/policy/simulate` |
| Supervisión humana | Cola de aprobación persistente y por inquilino (`/api/v1/approvals`), puerta `agent-approval`, aprobación o rechazo con ID del revisor y motivación, métricas de latencia |
| Privacidad | Redacción reversible antes de la inferencia y restauración después (`llm-pii-shield`); contenido de auditoría solo con hash por defecto |
| Control RAG | Verificación de anclaje, citas e inyección de instrucciones (`rag-grounding-gate`) |
| Gobernanza de herramientas | `POST /api/v1/tools/evaluate` devuelve `ALLOW`, `BLOCK` o `REQUIRE_APPROVAL`; los argumentos se redactan antes de almacenarse |
| Evidencia | Paquete de evidencia de cumplimiento firmado (`GET /api/v1/reports/bundle`, `ai-harness report bundle/verify-bundle`): manifiesto, borrador del anexo IV, registro art. 49, cadena de auditoría con prueba, CBOM, lista FRIA, aviso legal; la verificación rechaza archivos no listados, entradas duplicadas, archivos sobredimensionados y path traversal |
| Auditoría | Cadena de hash SHA-256 segura en concurrencia con firmas HMAC opcionales, aislamiento por inquilino, endpoint y CLI de verificación; si el cliente corta a mitad del flujo se registra un evento `stream_aborted` y la cadena sigue siendo válida |
| Consola | Consola web europea sin build en `/console`: inicio de sesión, insignia de rol e inquilino, simulador de políticas con **escenarios de ejemplo** en un clic, filtros y ficha de aprobación, decisiones, pestaña de auditoría y evidencia, DE/EN/FR/IT/ES, tema claro/oscuro |
| Playground | Space de Gradio autónomo en `hf_space/` (sin LLM y sin clave de API): clasificador determinista del Reglamento de IA con escenarios europeos, vista previa de redacción en directo, simulación de políticas y demostración de cadena de hash con botón de manipulación funcional |
| Observabilidad | `/metrics` de Prometheus (sin indicaciones, datos personales ni ID de inquilino en las etiquetas), trazas de OpenTelemetry, registros JSON estructurados |
| Persistencia | SQLite (sin configuración) o PostgreSQL 16 mediante SQLAlchemy asíncrono y migraciones de Alembic |
| Despliegue | Dockerfile multi-etapa, pila Compose (Postgres + OTel + Jaeger), chart de Helm con contenedor no root en solo lectura, sondas, HPA, PDB, Ingress, referencias a Secret |
| Cadena de suministro | CI (lint, tipos, pruebas, validación de YAML/política/Helm); flujo de release con etiquetas `v*` (sdist/wheel, SBOM SPDX, imagen GHCR con procedencia); flujo de docs compila MkDocs en modo estricto y publica GitHub Pages |
| Documentación | README en inglés, alemán, francés, italiano y español, sitio MkDocs Material, índice `llms.txt`, `CITATION.cff`, plantillas de contribución y Dependabot |

---

## Paquetes del ecosistema integrados

Cinco paquetes complementarios son extras opcionales (`pii`, `rag`, `hitl`, `pqc`, `edge`, `all`, `postgres`, `docs`). Cada adaptador se activa en `config.yaml`, informa de su versión en `/api/v1/health` y sigue `fail_mode: closed | open`.

| Paquete | Extra | Papel en el harness |
| --- | --- | --- |
| `llm-pii-shield` | `pii` | Detección y redacción reversibles antes de la inferencia, restauración después |
| `rag-grounding-gate` | `rag` | Puntuación de anclaje, control de citas e inyección de instrucciones para respuestas RAG |
| `agent-approval` | `hitl` | Puerta human-in-the-loop y puente de archivos tras la cola de aprobación |
| `pqc-cbom-scan` | `pqc` | Análisis de criptografía postcuántica representado como CBOM CycloneDX en informes y paquetes de evidencia |
| `llm-edge-runtime` | `edge` | Adaptador de ejecución edge consciente del presupuesto para decisiones de enrutamiento |

---

## Playground interactivo y consola web

**Hugging Face Space (`hf_space/`)** — aplicación Gradio autónoma, lista para desplegar sin proveedor de modelo ni clave de API:

- Clasificador determinista del Reglamento de IA con escenarios precargados: puntuación social prohibida (art. 5), preselección de candidatos y puntuación crediticia bancaria (anexo III), chatbot de atención al cliente con datos personales, divulgación de contenido sintético (art. 50).
- Vista previa de redacción en directo con `llm-pii-shield` si está instalado; en caso contrario, mensaje de estado honesto.
- Simulación de políticas y cadena de auditoría con hash SHA-256 con **Verificar cadena**, **Manipular entrada n.º 2** (muestra la secuencia exacta rota) y **Restablecer cadena**.

**Consola web (`/console/`)** — servida en el mismo origen sin paso de build ni peticiones CDN externas:

- **Inicio de sesión y contexto:** inicio opcional con clave de API (clave en `sessionStorage`), rol e inquilino visibles cuando la autenticación está activa.
- **Panorama y finalidades:** estado de salud, estado de adaptadores, versión de política, registro art. 49.
- **Simulador de políticas:** carga un escenario de ejemplo con un clic y ejecuta la clasificación, la vista previa de redacción y las decisiones art. 14/50 sin llamar al modelo.
- **Aprobaciones:** filtra por estado y nivel de riesgo, abre la ficha de detalle, aprueba o rechaza con motivación.
- **Auditoría y evidencia:** verifica la cadena de auditoría, actualiza una instantánea de `/metrics` y descarga el paquete de evidencia firmado en ZIP.
- **Idiomas y tema:** DE/EN/FR/IT/ES con pruebas automáticas de paridad de claves de traducción, modo claro y oscuro.

---

## Benchmarks

Medidos localmente con `benchmarks/run_gateway_bench.py` (cliente ASGI en proceso con upstream simulado determinista — solo sobrecoste de framework y pipeline; se excluye la latencia real de modelo y red). Contexto: Apple M2, 8 CPU, macOS 27.3 arm64, CPython 3.12.4, 150 iteraciones tras 20 de calentamiento, `config.yaml` del repositorio con persistencia de auditoría SQLite y límite de frecuencia desactivado.

| Modo | p50 (ms) | p95 (ms) | p99 (ms) | Peticiones/s |
| --- | ---: | ---: | ---: | ---: |
| `baseline_pass_through` | 0,064 | 0,100 | 0,316 | 6114,87 |
| `full_compliance` | 1,469 | 1,627 | 1,907 | 671,90 |
| `streaming` | 1,653 | 1,803 | 1,898 | 598,27 |

Método completo, valores medios/mín/máx y reproducción: [docs/benchmarks.md](docs/benchmarks.md). Los valores varían según la carga de la máquina y el hardware.

---

## Documentación

| Documento | Contenido |
| --- | --- |
| [Sitio de documentación](https://miladsaraf.github.io/enterprise-ai-compliance-harness/) | Sitio MkDocs Material publicado (GitHub Pages) |
| [Arquitectura](docs/architecture.md) | Flujo de peticiones, componentes, modelo de datos, modos de despliegue |
| [Correspondencia Reglamento IA](docs/eu-ai-act-mapping.md) | Art. 5, 6(3), 14, 49, 50, anexos III/IV y plazos |
| [Seguridad y RBAC](docs/security-and-rbac.md) | Modos de autenticación, roles, aislamiento por inquilino, límites de frecuencia, cabeceras, endurecimiento |
| [Política como código](docs/policy-as-code.md) | Esquema PolicyBundle, validación, diff, simulador, excepciones, sobrescrituras |
| [Despliegue](docs/deployment.md) | Local, Docker Compose, PostgreSQL, Kubernetes/Helm, visibilidad de GHCR, observabilidad |
| [SDK y CLI](docs/sdk-and-cli.md) | SDK de Python, comandos CLI, resumen de la API, ejemplo de streaming |
| [Benchmarks](docs/benchmarks.md) | Método, contexto de hardware y sobrecoste medido |
| [Runbook](docs/runbook.md) | Copias de seguridad, rotación de claves, verificación de auditoría, exportación de evidencia, respuesta a incidentes |

Metadatos del proyecto: [llms.txt](llms.txt), [CITATION.cff](CITATION.cff), [CHANGELOG.md](CHANGELOG.md), [SECURITY.md](SECURITY.md), [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

Otros idiomas: [English](README.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Italiano](README.it.md).

---

## Límites honestos

| Área | Límite |
| --- | --- |
| Clasificación de riesgos | Las reglas deterministas de expresiones regulares y palabras clave son valores técnicos configurables, no una calificación jurídica; el operador y sus asesores deben validar las reglas para cada caso de uso |
| Efecto jurídico | El harness aporta aplicación técnica y evidencia, no asesoramiento jurídico, evaluación de conformidad, marcado CE, DPIA ni FRIA |
| Detección de datos personales | Depende de `llm-pii-shield`; puede pasar por alto identificadores contextuales o nuevos y redactar en exceso; probar con datos representativos |
| Restauración | Restaura los marcadores en las respuestas; si una aplicación elimina marcadores o usa formatos personalizados no admitidos, probar la restauración de extremo a extremo |
| Streaming | Las decisiones de cumplimiento ocurren antes del flujo; los controles RAG en streaming operan sobre la ruta de respuesta ensamblada según la configuración |
| Límite de frecuencia | El cubo de fichas en memoria por defecto es por proceso; usar un backend compartido (por ejemplo Redis mediante la interfaz del limitador) para cuotas multi-réplica |
| Cadena de auditoría | El encadenamiento por hash detecta cambios en filas dentro de una base de datos; no impide que un administrador elimine o sustituya toda la base. Anclar externamente las cabezas de cadena exportadas o los paquetes de evidencia |
| Clave de firma | Las firmas HMAC protegen la integridad del manifiesto y los eventos solo si `AIH_AUDIT_SIGNING_KEY` se mantiene en secreto y se rota con cuidado; rotarla afecta la verificación de paquetes anteriores |
| CBOM | Una salida CycloneDX real requiere `pqc-cbom-scan`; sin él, el paquete incluye una nota explícita de no disponibilidad, no un resultado de análisis |
| Inquilinos | El aislamiento se aplica en las consultas de la API y la auditoría; un administrador de la base compartida aún puede acceder a todas las filas — usar bases de datos o esquemas separados cuando sea necesario |
| Docker | La CLI de Docker no estaba disponible en la máquina de desarrollo; la imagen y la pila Compose no se ejecutaron localmente; la CI valida el YAML y el flujo de release construye y publica la imagen |
| Consola web | Requiere JavaScript; servida en el mismo origen sin recursos externos; pensada como consola de operador, no como proveedor de identidad multiusuario (solo claves de API) |
| Playground | `hf_space/` se valida con pruebas unitarias de sus manejadores; la interfaz del Space alojado no se despliega ni se comprueba visualmente desde este repositorio |
| Benchmarks | Los valores ASGI en proceso miden el sobrecoste de framework y pipeline con un upstream simulado determinista; se excluye la latencia real de modelo y red |

---

## Licencia

MIT — véase [LICENSE](LICENSE).

> **Aviso legal:** Este software es una capa técnica de aplicación y evidencia. No es asesoramiento jurídico, dictamen legal ni certificación regulatoria. Véase [docs/eu-ai-act-mapping.md](docs/eu-ai-act-mapping.md) para el alcance y los límites.
