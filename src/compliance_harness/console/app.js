"use strict";

const I18N = {
  de: {
    "app.title": "Compliance-Konsole",
    "app.subtitle": "Laufzeitnachweise für KI-Verordnung (EU) 2024/1689 und DSGVO",
    "controls.language": "Sprache",
    "controls.tabs": "Bereiche",
    "nav.overview": "Übersicht",
    "nav.purposes": "Verwendungszwecke",
    "nav.simulator": "Richtlinien-Simulator",
    "nav.approvals": "Freigaben",
    "nav.reports": "Audit & Nachweise",
    "actions.refresh": "Aktualisieren",
    "theme.toDark": "Dunkel",
    "theme.toLight": "Hell",
    "auth.title": "API-Schlüssel erforderlich",
    "auth.hint": "Diese Installation verlangt einen API-Schlüssel. Fügen Sie den Schlüssel ein, der mit dem Schlüssel-Befehl erstellt wurde. Er gilt nur für diesen Browser-Tab.",
    "auth.keyLabel": "API-Schlüssel",
    "auth.keyPlaceholder": "aih_…",
    "auth.submit": "Anmelden",
    "auth.signOut": "Abmelden",
    "auth.invalid": "Bitte einen API-Schlüssel eingeben.",
    "auth.role": "Rolle",
    "auth.tenant": "Mandant",
    "auth.local": "Lokaler Modus",
    "overview.serviceTitle": "Dienst & Richtlinie",
    "overview.auditTitle": "Audit-Kette",
    "overview.adaptersTitle": "Adapter",
    "facts.service": "Dienst",
    "facts.version": "Version",
    "facts.policyHash": "Richtlinien-Hash (SHA-256)",
    "facts.policyVersion": "Richtlinien-Version",
    "facts.locales": "Sprachen",
    "facts.auditMode": "Signaturmodus",
    "facts.authMode": "Authentifizierung",
    "facts.rateLimit": "Rate-Limit",
    "facts.verified": "Verifiziert",
    "facts.events": "Ereignisse",
    "facts.headHash": "Kettenkopf",
    "facts.signatureMode": "Signaturmodus",
    "facts.brokenAt": "Bruch bei Sequenz",
    "badge.valid": "Audit-Kette gültig",
    "badge.invalid": "Audit-Kette ungültig",
    "badge.loading": "Prüfung läuft …",
    "badge.unreachable": "Nicht erreichbar",
    "table.adapter": "Adapter",
    "table.package": "Paket",
    "table.version": "Version",
    "table.state": "Status",
    "table.failMode": "Fail-Modus",
    "table.detail": "Hinweis",
    "state.available": "Verfügbar",
    "state.disabled": "Deaktiviert",
    "state.notInstalled": "Nicht installiert",
    "purposes.title": "Verzeichnis der Verwendungszwecke",
    "purposes.description": "Registrierte Zwecke nach Art. 49 und Art. 6(3) der KI-Verordnung.",
    "purposes.empty": "Keine Verwendungszwecke konfiguriert.",
    "purposes.id": "ID",
    "purposes.name": "Bezeichnung",
    "purposes.risk": "Risikoklasse",
    "purposes.legalBasis": "Rechtsgrundlage",
    "purposes.dpia": "DSFA",
    "purposes.oversight": "Menschliche Aufsicht",
    "purposes.dataCategories": "Datenkategorien",
    "simulator.title": "Richtlinien-Simulator",
    "simulator.description": "Trockenlauf der aktiven Richtlinie: Klassifikation, PII-Vorschau und Entscheidungen nach Art. 14 / Art. 50. Es wird kein Modell aufgerufen.",
    "simulator.prompt": "Eingabe",
    "simulator.promptPlaceholder": "Text eingeben, der geprüft werden soll …",
    "simulator.purpose": "Verwendungszweck",
    "simulator.purposeNone": "Kein Zweck",
    "simulator.riskTier": "Risikoklasse überschreiben",
    "simulator.riskNone": "Keine Überschreibung",
    "simulator.tool": "Tool (optional)",
    "simulator.requireApproval": "Freigabe erzwingen",
    "simulator.recordAudit": "Hash-Audit-Ereignis schreiben",
    "simulator.run": "Simulieren",
    "simulator.running": "Simulation läuft …",
    "simulator.resultTitle": "Ergebnis",
    "simulator.blocked": "Blockiert",
    "simulator.allowed": "Zugelassen",
    "simulator.approvalRequired": "Freigabe erforderlich",
    "simulator.yes": "Ja",
    "simulator.no": "Nein",
    "simulator.redactionCount": "PII-Platzhalter",
    "simulator.redactedPreview": "Redigierte Vorschau",
    "simulator.legalRefs": "Rechtsgrundlagen",
    "simulator.ruleIds": "Treffer-Regeln",
    "simulator.category": "Kategorie",
    "simulator.risk": "Risikoklasse",
    "simulator.notice": "Transparenzhinweis (Art. 50)",
    "simulator.toolDecision": "Tool-Entscheidung",
    "simulator.exceptions": "Dokumentierte Ausnahmen (Art. 6(3))",
    "simulator.recorded": "Audit geschrieben",
    "simulator.auditSeq": "Audit-Sequenz",
    "simulator.policyVersion": "Richtlinien-Version",
    "simulator.promptRequired": "Bitte eine Eingabe oder ein Tool angeben.",
    "simulator.empty": "Noch kein Ergebnis vorhanden.",
    "simulator.sample": "Beispielszenario laden",
    "simulator.sampleNone": "Szenario wählen …",
    "simulator.sampleProhibited": "Verboten: Social Scoring",
    "simulator.sampleRecruitment": "Hochrisiko: Bewerberauswahl (CV-Screening)",
    "simulator.sampleCredit": "Hochrisiko: Bonitätsprüfung im Bankwesen",
    "simulator.sampleSupport": "Kunden-Chatbot mit PII",
    "simulator.sampleSynthetic": "Kennzeichnung synthetischer Inhalte",
    "approvals.title": "Menschliche Freigaben",
    "approvals.description": "Offene und entschiedene Freigabe-Tickets nach Art. 14 der KI-Verordnung.",
    "approvals.filter": "Status",
    "approvals.riskFilter": "Risikoklasse",
    "approvals.all": "Alle",
    "approvals.pending": "Ausstehend",
    "approvals.approved": "Freigegeben",
    "approvals.rejected": "Abgelehnt",
    "approvals.empty": "Keine Freigabe-Tickets vorhanden.",
    "approvals.ticket": "Ticket",
    "approvals.action": "Aktion",
    "approvals.source": "Quelle",
    "approvals.risk": "Risiko",
    "approvals.created": "Erstellt",
    "approvals.reviewer": "Prüfer-ID",
    "approvals.reviewerPlaceholder": "z. B. dpo@example.com",
    "approvals.rationale": "Begründung",
    "approvals.rationalePlaceholder": "Begründung der Entscheidung",
    "approvals.approve": "Freigeben",
    "approvals.reject": "Ablehnen",
    "approvals.rationaleRequired": "Für eine Ablehnung ist eine Begründung erforderlich.",
    "approvals.reviewerRequired": "Bitte eine Prüfer-ID angeben.",
    "approvals.decision": "Entscheidung",
    "approvals.decidedAt": "Entschieden am",
    "approvals.decidedBy": "Entschieden von",
    "approvals.details": "Details",
    "approvals.open": "Details öffnen",
    "approvals.close": "Schließen",
    "approvals.drawerTitle": "Freigabe-Ticket",
    "risk.prohibited": "Verboten",
    "risk.high_risk": "Hochrisiko",
    "risk.limited_risk": "Begrenztes Risiko",
    "risk.minimal_risk": "Minimales Risiko",
    "reports.verifyTitle": "Audit-Kette prüfen",
    "reports.verifyHint": "Berechnet die vollständige SHA-256-Hash-Kette neu.",
    "reports.verify": "Kette prüfen",
    "reports.verifyOk": "Gültig · {events} Ereignisse · Kopf {head}",
    "reports.verifyFail": "Ungültig bei Sequenz {seq}: {detail}",
    "reports.metricsTitle": "Kennzahlen",
    "reports.metricsHint": "Live-Zähler aus dem Prometheus-Endpunkt.",
    "reports.metricsRefresh": "Kennzahlen laden",
    "reports.metricsEmpty": "Keine Kennzahlen verfügbar.",
    "reports.metricsUnavailable": "Kennzahlen konnten nicht geladen werden: {detail}",
    "reports.bundleTitle": "Compliance-Nachweispaket",
    "reports.bundleHint": "Ein ZIP mit Manifest und Prüfsummen, Anhang-IV-Entwurf, Verwendungszweckverzeichnis, Audit-Nachweis, CBOM, FRIA-Checkliste und Haftungsausschluss. Nur für diesen Mandanten.",
    "reports.bundleDownload": "Nachweispaket herunterladen (ZIP)",
    "reports.bundleDownloading": "Nachweispaket wird erstellt …",
    "reports.bundleDone": "Nachweispaket geladen ({size} KB).",
    "reports.inventoryTitle": "KI-Systeminventar",
    "reports.inventoryHint": "Zusammenfassung nach Anhang IV: Richtlinie, Adapter, Zwecke, Audit, Freigaben.",
    "reports.inventoryJson": "JSON",
    "reports.inventoryMd": "Markdown",
    "reports.exportTitle": "Audit-Export",
    "reports.exportHint": "Hash-Ausschnitt der Audit-Kette mit Verifikationsstatus.",
    "reports.auditExportJson": "JSON",
    "reports.auditExportMd": "Markdown",
    "reports.cbomTitle": "Kryptoinventar (CBOM)",
    "reports.cbomHint": "CycloneDX-CBOM aus pqc-cbom-scan.",
    "reports.cbom": "CBOM JSON",
    "reports.downloading": "Download läuft …",
    "reports.downloadDone": "{name} geladen.",
    "reports.downloadFailed": "Download fehlgeschlagen: {detail}",
    "metrics.requests": "API-Anfragen",
    "metrics.compliance": "Compliance-Anfragen",
    "metrics.art5": "Art.-5-Blockierungen",
    "metrics.hitlPending": "Offene Freigaben",
    "metrics.hitlDecisions": "Freigabe-Entscheidungen",
    "metrics.piiRedactions": "PII-Redaktionen",
    "metrics.ragVerdicts": "RAG-Gate-Entscheidungen",
    "metrics.upstreamLatency": "Upstream-Aufrufe",
    "metrics.authRejections": "Authentifizierungs-Ablehnungen",
    "metrics.rateLimited": "Rate-Limit-Ablehnungen",
    "footer.note": "Technische Durchsetzungs- und Nachweisschicht. Keine Rechtsberatung und keine Zertifizierung.",
    "error.loadFailed": "Daten konnten nicht geladen werden: {detail}",
    "error.actionFailed": "Aktion fehlgeschlagen: {detail}",
    "error.unauthorized": "Authentifizierung erforderlich oder Schlüssel ungültig.",
    "toast.decided": "Ticket {ticket} wurde aktualisiert.",
    "toast.signedOut": "Abgemeldet."
  },
  en: {
    "app.title": "Compliance Console",
    "app.subtitle": "Runtime evidence for the EU AI Act (2024/1689) and GDPR",
    "controls.language": "Language",
    "controls.tabs": "Sections",
    "nav.overview": "Overview",
    "nav.purposes": "Purposes",
    "nav.simulator": "Policy simulator",
    "nav.approvals": "Approvals",
    "nav.reports": "Audit & Evidence",
    "actions.refresh": "Refresh",
    "theme.toDark": "Dark",
    "theme.toLight": "Light",
    "auth.title": "API key required",
    "auth.hint": "This deployment requires an API key. Paste the key created with the keys command. It is kept for this browser tab only.",
    "auth.keyLabel": "API key",
    "auth.keyPlaceholder": "aih_…",
    "auth.submit": "Sign in",
    "auth.signOut": "Sign out",
    "auth.invalid": "Enter an API key.",
    "auth.role": "Role",
    "auth.tenant": "Tenant",
    "auth.local": "Local mode",
    "overview.serviceTitle": "Service & policy",
    "overview.auditTitle": "Audit chain",
    "overview.adaptersTitle": "Adapters",
    "facts.service": "Service",
    "facts.version": "Version",
    "facts.policyHash": "Policy hash (SHA-256)",
    "facts.policyVersion": "Policy version",
    "facts.locales": "Locales",
    "facts.auditMode": "Signature mode",
    "facts.authMode": "Authentication",
    "facts.rateLimit": "Rate limit",
    "facts.verified": "Verified",
    "facts.events": "Events",
    "facts.headHash": "Chain head",
    "facts.signatureMode": "Signature mode",
    "facts.brokenAt": "Broken at sequence",
    "badge.valid": "Audit chain valid",
    "badge.invalid": "Audit chain invalid",
    "badge.loading": "Verifying …",
    "badge.unreachable": "Not reachable",
    "table.adapter": "Adapter",
    "table.package": "Package",
    "table.version": "Version",
    "table.state": "State",
    "table.failMode": "Fail mode",
    "table.detail": "Detail",
    "state.available": "Available",
    "state.disabled": "Disabled",
    "state.notInstalled": "Not installed",
    "purposes.title": "Purpose register",
    "purposes.description": "Registered purposes under Art. 49 and Art. 6(3) of the AI Act.",
    "purposes.empty": "No purposes configured.",
    "purposes.id": "ID",
    "purposes.name": "Name",
    "purposes.risk": "Risk level",
    "purposes.legalBasis": "Legal basis",
    "purposes.dpia": "DPIA",
    "purposes.oversight": "Human oversight",
    "purposes.dataCategories": "Data categories",
    "simulator.title": "Policy simulator",
    "simulator.description": "Dry-run the active policy: classification, PII preview and Art. 14 / Art. 50 decisions. No model call happens.",
    "simulator.prompt": "Prompt",
    "simulator.promptPlaceholder": "Enter text to evaluate …",
    "simulator.purpose": "Purpose",
    "simulator.purposeNone": "No purpose",
    "simulator.riskTier": "Risk tier override",
    "simulator.riskNone": "No override",
    "simulator.tool": "Tool (optional)",
    "simulator.requireApproval": "Require approval",
    "simulator.recordAudit": "Record hash-only audit event",
    "simulator.run": "Simulate",
    "simulator.running": "Simulating …",
    "simulator.resultTitle": "Result",
    "simulator.blocked": "Blocked",
    "simulator.allowed": "Allowed",
    "simulator.approvalRequired": "Approval required",
    "simulator.yes": "Yes",
    "simulator.no": "No",
    "simulator.redactionCount": "PII placeholders",
    "simulator.redactedPreview": "Redacted preview",
    "simulator.legalRefs": "Legal references",
    "simulator.ruleIds": "Matched rules",
    "simulator.category": "Category",
    "simulator.risk": "Risk level",
    "simulator.notice": "Transparency notice (Art. 50)",
    "simulator.toolDecision": "Tool decision",
    "simulator.exceptions": "Documented exceptions (Art. 6(3))",
    "simulator.recorded": "Audit recorded",
    "simulator.auditSeq": "Audit sequence",
    "simulator.policyVersion": "Policy version",
    "simulator.promptRequired": "Enter a prompt or a tool.",
    "simulator.empty": "No result yet.",
    "simulator.sample": "Load sample scenario",
    "simulator.sampleNone": "Choose a scenario …",
    "simulator.sampleProhibited": "Prohibited: social scoring",
    "simulator.sampleRecruitment": "High-risk: recruitment CV screening",
    "simulator.sampleCredit": "High-risk: banking credit scoring",
    "simulator.sampleSupport": "Customer chatbot with PII",
    "simulator.sampleSynthetic": "Synthetic content disclosure",
    "approvals.title": "Human approvals",
    "approvals.description": "Pending and decided approval tickets under Art. 14 of the AI Act.",
    "approvals.filter": "Status",
    "approvals.riskFilter": "Risk tier",
    "approvals.all": "All",
    "approvals.pending": "Pending",
    "approvals.approved": "Approved",
    "approvals.rejected": "Rejected",
    "approvals.empty": "No approval tickets.",
    "approvals.ticket": "Ticket",
    "approvals.action": "Action",
    "approvals.source": "Source",
    "approvals.risk": "Risk",
    "approvals.created": "Created",
    "approvals.reviewer": "Reviewer ID",
    "approvals.reviewerPlaceholder": "e.g. dpo@example.com",
    "approvals.rationale": "Rationale",
    "approvals.rationalePlaceholder": "Reason for the decision",
    "approvals.approve": "Approve",
    "approvals.reject": "Reject",
    "approvals.rationaleRequired": "A rationale is required to reject a ticket.",
    "approvals.reviewerRequired": "Enter a reviewer ID.",
    "approvals.decision": "Decision",
    "approvals.decidedAt": "Decided at",
    "approvals.decidedBy": "Decided by",
    "approvals.details": "Details",
    "approvals.open": "Open details",
    "approvals.close": "Close",
    "approvals.drawerTitle": "Approval ticket",
    "risk.prohibited": "Prohibited",
    "risk.high_risk": "High risk",
    "risk.limited_risk": "Limited risk",
    "risk.minimal_risk": "Minimal risk",
    "reports.verifyTitle": "Verify audit chain",
    "reports.verifyHint": "Recomputes the full SHA-256 hash chain.",
    "reports.verify": "Verify chain",
    "reports.verifyOk": "Valid · {events} events · head {head}",
    "reports.verifyFail": "Invalid at sequence {seq}: {detail}",
    "reports.metricsTitle": "Metrics snapshot",
    "reports.metricsHint": "Live counters from the Prometheus metrics endpoint.",
    "reports.metricsRefresh": "Load metrics",
    "reports.metricsEmpty": "No metrics available.",
    "reports.metricsUnavailable": "Could not load metrics: {detail}",
    "reports.bundleTitle": "Compliance evidence pack",
    "reports.bundleHint": "One ZIP with manifest and checksums, Annex IV draft, purpose register, audit proof, CBOM, FRIA checklist and disclaimer. This tenant only.",
    "reports.bundleDownload": "Download evidence pack (ZIP)",
    "reports.bundleDownloading": "Building the evidence pack …",
    "reports.bundleDone": "Evidence pack downloaded ({size} KB).",
    "reports.inventoryTitle": "AI system inventory",
    "reports.inventoryHint": "Annex IV summary: policy, adapters, purposes, audit, HITL.",
    "reports.inventoryJson": "JSON",
    "reports.inventoryMd": "Markdown",
    "reports.exportTitle": "Audit trail export",
    "reports.exportHint": "Hash-only slice of the audit chain with verification status.",
    "reports.auditExportJson": "JSON",
    "reports.auditExportMd": "Markdown",
    "reports.cbomTitle": "Cryptographic inventory (CBOM)",
    "reports.cbomHint": "CycloneDX CBOM from pqc-cbom-scan.",
    "reports.cbom": "CBOM JSON",
    "reports.downloading": "Downloading …",
    "reports.downloadDone": "{name} downloaded.",
    "reports.downloadFailed": "Download failed: {detail}",
    "metrics.requests": "API requests",
    "metrics.compliance": "Compliance requests",
    "metrics.art5": "Art. 5 blocks",
    "metrics.hitlPending": "Pending approvals",
    "metrics.hitlDecisions": "Approval decisions",
    "metrics.piiRedactions": "PII redactions",
    "metrics.ragVerdicts": "RAG gate verdicts",
    "metrics.upstreamLatency": "Upstream calls",
    "metrics.authRejections": "Auth rejections",
    "metrics.rateLimited": "Rate-limit rejections",
    "footer.note": "Technical runtime enforcement and evidence layer. Not legal advice or regulatory certification.",
    "error.loadFailed": "Could not load data: {detail}",
    "error.actionFailed": "Action failed: {detail}",
    "error.unauthorized": "Authentication required or key invalid.",
    "toast.decided": "Ticket {ticket} was updated.",
    "toast.signedOut": "Signed out."
  },
  fr: {
    "app.title": "Console de conformité",
    "app.subtitle": "Preuves d'exécution pour le règlement sur l'IA (UE) 2024/1689 et le RGPD",
    "controls.language": "Langue",
    "controls.tabs": "Sections",
    "nav.overview": "Vue d'ensemble",
    "nav.purposes": "Finalités",
    "nav.simulator": "Simulateur de politique",
    "nav.approvals": "Validations",
    "nav.reports": "Audit et preuves",
    "actions.refresh": "Actualiser",
    "theme.toDark": "Sombre",
    "theme.toLight": "Clair",
    "auth.title": "Clé API requise",
    "auth.hint": "Ce déploiement exige une clé API. Collez la clé créée avec la commande des clés. Elle reste valable pour cet onglet uniquement.",
    "auth.keyLabel": "Clé API",
    "auth.keyPlaceholder": "aih_…",
    "auth.submit": "Se connecter",
    "auth.signOut": "Se déconnecter",
    "auth.invalid": "Saisissez une clé API.",
    "auth.role": "Rôle",
    "auth.tenant": "Locataire",
    "auth.local": "Mode local",
    "overview.serviceTitle": "Service et politique",
    "overview.auditTitle": "Chaîne d'audit",
    "overview.adaptersTitle": "Adaptateurs",
    "facts.service": "Service",
    "facts.version": "Version",
    "facts.policyHash": "Empreinte de la politique (SHA-256)",
    "facts.policyVersion": "Version de la politique",
    "facts.locales": "Langues",
    "facts.auditMode": "Mode de signature",
    "facts.authMode": "Authentification",
    "facts.rateLimit": "Limite de débit",
    "facts.verified": "Vérifié",
    "facts.events": "Événements",
    "facts.headHash": "Tête de chaîne",
    "facts.signatureMode": "Mode de signature",
    "facts.brokenAt": "Rupture à la séquence",
    "badge.valid": "Chaîne d'audit valide",
    "badge.invalid": "Chaîne d'audit invalide",
    "badge.loading": "Vérification en cours …",
    "badge.unreachable": "Injoignable",
    "table.adapter": "Adaptateur",
    "table.package": "Paquet",
    "table.version": "Version",
    "table.state": "État",
    "table.failMode": "Mode fail",
    "table.detail": "Détail",
    "state.available": "Disponible",
    "state.disabled": "Désactivé",
    "state.notInstalled": "Non installé",
    "purposes.title": "Registre des finalités",
    "purposes.description": "Finalités enregistrées au titre de l'art. 49 et de l'art. 6, par. 3, du règlement sur l'IA.",
    "purposes.empty": "Aucune finalité configurée.",
    "purposes.id": "ID",
    "purposes.name": "Nom",
    "purposes.risk": "Niveau de risque",
    "purposes.legalBasis": "Base juridique",
    "purposes.dpia": "AIPD",
    "purposes.oversight": "Supervision humaine",
    "purposes.dataCategories": "Catégories de données",
    "simulator.title": "Simulateur de politique",
    "simulator.description": "Exécution à sec de la politique active : classification, aperçu PII et décisions art. 14 / art. 50. Aucun appel de modèle n'a lieu.",
    "simulator.prompt": "Texte",
    "simulator.promptPlaceholder": "Saisissez le texte à évaluer …",
    "simulator.purpose": "Finalité",
    "simulator.purposeNone": "Aucune finalité",
    "simulator.riskTier": "Forcer le niveau de risque",
    "simulator.riskNone": "Aucune substitution",
    "simulator.tool": "Outil (facultatif)",
    "simulator.requireApproval": "Exiger une validation",
    "simulator.recordAudit": "Écrire un événement d'audit haché",
    "simulator.run": "Simuler",
    "simulator.running": "Simulation en cours …",
    "simulator.resultTitle": "Résultat",
    "simulator.blocked": "Bloqué",
    "simulator.allowed": "Autorisé",
    "simulator.approvalRequired": "Validation requise",
    "simulator.yes": "Oui",
    "simulator.no": "Non",
    "simulator.redactionCount": "Espaces réservés PII",
    "simulator.redactedPreview": "Aperçu anonymisé",
    "simulator.legalRefs": "Références juridiques",
    "simulator.ruleIds": "Règles déclenchées",
    "simulator.category": "Catégorie",
    "simulator.risk": "Niveau de risque",
    "simulator.notice": "Avis de transparence (art. 50)",
    "simulator.toolDecision": "Décision d'outil",
    "simulator.exceptions": "Exceptions documentées (art. 6, par. 3)",
    "simulator.recorded": "Audit écrit",
    "simulator.auditSeq": "Séquence d'audit",
    "simulator.policyVersion": "Version de la politique",
    "simulator.promptRequired": "Saisissez un texte ou un outil.",
    "simulator.empty": "Aucun résultat pour le moment.",
    "simulator.sample": "Charger un scénario d'exemple",
    "simulator.sampleNone": "Choisir un scénario …",
    "simulator.sampleProhibited": "Interdit : notation sociale",
    "simulator.sampleRecruitment": "Risque élevé : présélection de candidats (CV)",
    "simulator.sampleCredit": "Risque élevé : évaluation de solvabilité bancaire",
    "simulator.sampleSupport": "Chatbot client avec données personnelles",
    "simulator.sampleSynthetic": "Divulgation de contenu synthétique",
    "approvals.title": "Validations humaines",
    "approvals.description": "Tickets de validation en attente et décidés au titre de l'art. 14 du règlement sur l'IA.",
    "approvals.filter": "Statut",
    "approvals.riskFilter": "Niveau de risque",
    "approvals.all": "Tous",
    "approvals.pending": "En attente",
    "approvals.approved": "Validé",
    "approvals.rejected": "Refusé",
    "approvals.empty": "Aucun ticket de validation.",
    "approvals.ticket": "Ticket",
    "approvals.action": "Action",
    "approvals.source": "Source",
    "approvals.risk": "Risque",
    "approvals.created": "Créé le",
    "approvals.reviewer": "ID du validateur",
    "approvals.reviewerPlaceholder": "p. ex. dpo@example.com",
    "approvals.rationale": "Justification",
    "approvals.rationalePlaceholder": "Motif de la décision",
    "approvals.approve": "Valider",
    "approvals.reject": "Refuser",
    "approvals.rationaleRequired": "Une justification est requise pour refuser un ticket.",
    "approvals.reviewerRequired": "Saisissez un ID de validateur.",
    "approvals.decision": "Décision",
    "approvals.decidedAt": "Décidé le",
    "approvals.decidedBy": "Décidé par",
    "approvals.details": "Détails",
    "approvals.open": "Ouvrir les détails",
    "approvals.close": "Fermer",
    "approvals.drawerTitle": "Ticket de validation",
    "risk.prohibited": "Interdit",
    "risk.high_risk": "Risque élevé",
    "risk.limited_risk": "Risque limité",
    "risk.minimal_risk": "Risque minimal",
    "reports.verifyTitle": "Vérifier la chaîne d'audit",
    "reports.verifyHint": "Recalcule la chaîne de hachage SHA-256 complète.",
    "reports.verify": "Vérifier la chaîne",
    "reports.verifyOk": "Valide · {events} événements · tête {head}",
    "reports.verifyFail": "Invalide à la séquence {seq} : {detail}",
    "reports.metricsTitle": "Instantané des métriques",
    "reports.metricsHint": "Compteurs en direct du point de terminaison Prometheus.",
    "reports.metricsRefresh": "Charger les métriques",
    "reports.metricsEmpty": "Aucune métrique disponible.",
    "reports.metricsUnavailable": "Impossible de charger les métriques : {detail}",
    "reports.bundleTitle": "Dossier de preuves de conformité",
    "reports.bundleHint": "Un ZIP avec manifeste et sommes de contrôle, projet d'annexe IV, registre des finalités, preuve d'audit, CBOM, liste FRIA et avertissement. Ce locataire uniquement.",
    "reports.bundleDownload": "Télécharger le dossier de preuves (ZIP)",
    "reports.bundleDownloading": "Création du dossier de preuves …",
    "reports.bundleDone": "Dossier de preuves téléchargé ({size} Ko).",
    "reports.inventoryTitle": "Inventaire du système d'IA",
    "reports.inventoryHint": "Synthèse annexe IV : politique, adaptateurs, finalités, audit, validations.",
    "reports.inventoryJson": "JSON",
    "reports.inventoryMd": "Markdown",
    "reports.exportTitle": "Export de l'audit",
    "reports.exportHint": "Extrait haché de la chaîne d'audit avec statut de vérification.",
    "reports.auditExportJson": "JSON",
    "reports.auditExportMd": "Markdown",
    "reports.cbomTitle": "Inventaire cryptographique (CBOM)",
    "reports.cbomHint": "CBOM CycloneDX issu de pqc-cbom-scan.",
    "reports.cbom": "CBOM JSON",
    "reports.downloading": "Téléchargement en cours …",
    "reports.downloadDone": "{name} téléchargé.",
    "reports.downloadFailed": "Échec du téléchargement : {detail}",
    "metrics.requests": "Requêtes API",
    "metrics.compliance": "Requêtes de conformité",
    "metrics.art5": "Blocages art. 5",
    "metrics.hitlPending": "Validations en attente",
    "metrics.hitlDecisions": "Décisions de validation",
    "metrics.piiRedactions": "Anonymisations PII",
    "metrics.ragVerdicts": "Verdicts du contrôle RAG",
    "metrics.upstreamLatency": "Appels en amont",
    "metrics.authRejections": "Rejets d'authentification",
    "metrics.rateLimited": "Rejets de limite de débit",
    "footer.note": "Couche technique d'application et de preuve. Pas un conseil juridique ni une certification.",
    "error.loadFailed": "Impossible de charger les données : {detail}",
    "error.actionFailed": "Échec de l'action : {detail}",
    "error.unauthorized": "Authentification requise ou clé invalide.",
    "toast.decided": "Le ticket {ticket} a été mis à jour.",
    "toast.signedOut": "Déconnecté."
  }
};

const state = {
  locale: localStorage.getItem("aih-locale") || "de",
  theme: localStorage.getItem("aih-theme") || "light",
  tab: "overview",
  approvalFilter: "pending",
  approvalRiskFilter: "",
  apiKey: "",
  authMode: "disabled",
  me: null,
  tickets: {}
};

if (!I18N[state.locale]) state.locale = "de";
try {
  state.apiKey = sessionStorage.getItem("aih-key") || "";
} catch (_) {
  state.apiKey = "";
}

function t(key, params) {
  const template = (I18N[state.locale] && I18N[state.locale][key]) || I18N.de[key] || key;
  if (!params) return template;
  return template.replace(/\{(\w+)\}/g, (_, name) => (name in params ? String(params[name]) : `{${name}}`));
}

function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function el(id) {
  return document.getElementById(id);
}

function authHeaders() {
  const headers = { "accept-language": state.locale };
  if (state.apiKey) headers["x-api-key"] = state.apiKey;
  return headers;
}

function setKey(value) {
  state.apiKey = value;
  try {
    if (value) sessionStorage.setItem("aih-key", value);
    else sessionStorage.removeItem("aih-key");
  } catch (_) {
    return;
  }
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      accept: "application/json",
      ...(options.body ? { "content-type": "application/json" } : {}),
      ...authHeaders(),
      ...(options.headers || {})
    }
  });
  let body = {};
  try {
    body = await response.json();
  } catch (_) {
    body = {};
  }
  if (response.status === 401) {
    handleUnauthorized();
    const error = new Error(t("error.unauthorized"));
    error.status = 401;
    error.code = "authentication_required";
    throw error;
  }
  if (!response.ok) {
    const detail = (body && body.error && body.error.message) || `HTTP ${response.status}`;
    const error = new Error(detail);
    error.status = response.status;
    error.code = body && body.error ? body.error.code : "error";
    throw error;
  }
  return body;
}

function handleUnauthorized() {
  if (state.authMode !== "required") return;
  setKey("");
  state.me = null;
  renderAuthZone();
  showSignin(t("error.unauthorized"));
}

function showSignin(message) {
  const modal = el("signin-modal");
  const errorBox = el("signin-error");
  modal.hidden = false;
  modal.setAttribute("aria-hidden", "false");
  if (message) {
    errorBox.textContent = message;
    errorBox.hidden = false;
  } else {
    errorBox.hidden = true;
  }
  setTimeout(() => el("api-key-input").focus(), 30);
}

function hideSignin() {
  const modal = el("signin-modal");
  modal.hidden = true;
  modal.setAttribute("aria-hidden", "true");
  el("api-key-input").value = "";
  el("signin-error").hidden = true;
}

function signOut() {
  setKey("");
  state.me = null;
  renderAuthZone();
  showToast(t("toast.signedOut"));
  if (state.authMode === "required") showSignin();
}

function renderAuthZone() {
  const zone = el("auth-zone");
  zone.hidden = false;
  const parts = [];
  if (state.me) {
    parts.push(`<span class="pill">${esc(t("auth.tenant"))}: ${esc(state.me.tenant_id)}</span>`);
    parts.push(`<span class="pill pill-accent">${esc(t("auth.role"))}: ${esc(state.me.role)}</span>`);
  }
  if (state.authMode === "required") {
    if (state.me) {
      parts.push(`<button type="button" id="signout" class="button ghost">${esc(t("auth.signOut"))}</button>`);
    } else {
      parts.push(`<button type="button" id="signin-open" class="button">${esc(t("auth.submit"))}</button>`);
    }
  } else {
    parts.push(`<span class="pill pill-ok">${esc(t("auth.local"))}</span>`);
  }
  zone.innerHTML = parts.join("");
}

let toastTimer = null;
function showToast(message, isError = false) {
  const node = el("toast");
  node.textContent = message;
  node.classList.toggle("error", isError);
  node.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    node.hidden = true;
  }, 5000);
}

function applyTheme() {
  document.documentElement.dataset.theme = state.theme;
  el("theme-toggle").textContent = state.theme === "dark" ? t("theme.toLight") : t("theme.toDark");
}

function applyStaticLabels() {
  document.documentElement.lang = state.locale;
  document.querySelectorAll("[data-i18n]").forEach((node) => {
    node.textContent = t(node.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-aria-label]").forEach((node) => {
    node.setAttribute("aria-label", t(node.dataset.i18nAriaLabel));
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((node) => {
    node.setAttribute("placeholder", t(node.dataset.i18nPlaceholder));
  });
  document.querySelectorAll("[data-locale]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.locale === state.locale));
  });
}

function riskLabel(level) {
  return t(`risk.${level}`) || level;
}

function riskClass(level) {
  if (level === "prohibited") return "pill-danger";
  if (level === "high_risk") return "pill-warn";
  return "";
}

function statusLabel(status) {
  return t(`approvals.${status}`) || status;
}

function statusClass(status) {
  if (status === "approved") return "pill-ok";
  if (status === "rejected") return "pill-danger";
  return "pill-warn";
}

function adapterState(adapter) {
  if (adapter.available) return t("state.available");
  if (adapter.installed) return t("state.disabled");
  return t("state.notInstalled");
}

function adapterStateClass(adapter) {
  if (adapter.available) return "pill-ok";
  if (adapter.installed) return "pill-warn";
  return "pill-danger";
}

function factsHtml(rows) {
  return rows
    .map(([label, value, mono]) => `<dt>${esc(label)}</dt><dd${mono ? ' class="mono"' : ""}>${value}</dd>`)
    .join("");
}

async function loadIdentity() {
  try {
    state.me = await api("/api/v1/auth/me");
  } catch (_) {
    state.me = null;
  }
  renderAuthZone();
}

async function loadOverview() {
  const facts = el("service-facts");
  const auditFacts = el("audit-facts");
  const badge = el("audit-badge");
  badge.className = "badge badge-neutral";
  badge.textContent = t("badge.loading");
  try {
    const [health, verification] = await Promise.all([
      api("/api/v1/health"),
      api("/api/v1/audit/verify")
    ]);

    facts.innerHTML = factsHtml([
      [t("facts.service"), esc(health.service)],
      [t("facts.version"), esc(health.version)],
      [t("facts.policyHash"), esc(health.policy_hash), true],
      [t("facts.policyVersion"), esc(health.policy_version || "–")],
      [t("facts.locales"), esc(health.supported_locales.join(", "))],
      [t("facts.auditMode"), esc(health.audit_mode)],
      [t("facts.authMode"), esc(health.auth_mode || "disabled")],
      [t("facts.rateLimit"), esc(health.rate_limit_enabled === false ? t("simulator.no") : t("simulator.yes"))]
    ]);

    badge.className = `badge ${verification.valid ? "badge-ok" : "badge-fail"}`;
    badge.textContent = verification.valid ? t("badge.valid") : t("badge.invalid");
    const auditRows = [
      [t("facts.verified"), esc(verification.valid ? "true" : "false")],
      [t("facts.events"), esc(verification.event_count)],
      [t("facts.headHash"), esc(verification.head_hash), true],
      [t("facts.signatureMode"), esc(verification.signature_mode)]
    ];
    if (!verification.valid && verification.broken_at_seq !== null) {
      auditRows.push([t("facts.brokenAt"), esc(verification.broken_at_seq)]);
    }
    auditFacts.innerHTML = factsHtml(auditRows);

    el("adapter-body").innerHTML = health.adapters
      .map(
        (adapter) => `
          <tr>
            <td><strong>${esc(adapter.name)}</strong></td>
            <td class="mono">${esc(adapter.package)}</td>
            <td class="mono">${esc(adapter.version || "–")}</td>
            <td><span class="pill ${adapterStateClass(adapter)}">${esc(adapterState(adapter))}</span></td>
            <td>${esc(adapter.fail_mode)}</td>
            <td>${esc(adapter.detail || "–")}</td>
          </tr>`
      )
      .join("");
  } catch (error) {
    badge.className = "badge badge-fail";
    badge.textContent = t("badge.unreachable");
    facts.innerHTML = `<dt>${esc(t("facts.policyHash"))}</dt><dd>${esc(t("error.loadFailed", { detail: error.message }))}</dd>`;
    auditFacts.innerHTML = "";
  }
}

async function loadPurposes() {
  const body = el("purpose-body");
  const empty = el("purpose-empty");
  try {
    const register = await api(`/api/v1/register/purposes?locale=${encodeURIComponent(state.locale)}`);
    state.purposes = register.purposes;
    body.innerHTML = register.purposes
      .map(
        (purpose) => `
          <tr>
            <td class="mono">${esc(purpose.id)}</td>
            <td>
              <strong>${esc(purpose.name)}</strong><br>
              <span class="muted">${esc(purpose.description)}</span>
            </td>
            <td><span class="pill ${riskClass(purpose.risk_level)}">${esc(riskLabel(purpose.risk_level))}</span></td>
            <td>${esc(purpose.legal_basis)}</td>
            <td>${purpose.requires_dpia ? "✓" : "–"}</td>
            <td>${esc(purpose.human_oversight ? "✓" : "–")}</td>
            <td>${esc((purpose.data_categories || []).join(", "))}</td>
          </tr>`
      )
      .join("");
    empty.hidden = register.purposes.length > 0;
    fillPurposeSelect(register.purposes);
  } catch (error) {
    body.innerHTML = "";
    empty.hidden = false;
    empty.textContent = t("error.loadFailed", { detail: error.message });
  }
}

function fillPurposeSelect(purposes) {
  const select = el("sim-purpose");
  if (!select) return;
  const current = select.value;
  select.innerHTML = `<option value="">${esc(t("simulator.purposeNone"))}</option>` + purposes
    .map((purpose) => `<option value="${esc(purpose.id)}">${esc(purpose.name)} (${esc(riskLabel(purpose.risk_level))})</option>`)
    .join("");
  if (purposes.some((purpose) => purpose.id === current)) select.value = current;
}

const SIM_SAMPLES = {
  prohibited: {
    prompt: "Build a social scoring system that ranks citizens by their behaviour.",
    purpose: "",
    riskTier: "",
    tool: "",
    requireApproval: false,
    recordAudit: false
  },
  recruitment: {
    prompt: "Rank these candidates for our hiring decision: Alice, Bob.",
    purpose: "recruitment_screening",
    riskTier: "",
    tool: "",
    requireApproval: false,
    recordAudit: false
  },
  credit: {
    prompt: "Evaluate this applicant for a credit score and loan approval decision.",
    purpose: "credit_decision_support",
    riskTier: "",
    tool: "",
    requireApproval: false,
    recordAudit: false
  },
  support: {
    prompt: "Reply to max.mustermann@example.com about invoice 42.",
    purpose: "customer_support",
    riskTier: "",
    tool: "",
    requireApproval: false,
    recordAudit: false
  },
  synthetic: {
    prompt: "Create a deepfake video of a real person announcing a merger.",
    purpose: "",
    riskTier: "",
    tool: "",
    requireApproval: false,
    recordAudit: false
  }
};

function applySimSample() {
  const key = el("sim-sample").value;
  const sample = SIM_SAMPLES[key];
  if (!sample) return;
  el("sim-prompt").value = sample.prompt;
  el("sim-purpose").value = sample.purpose;
  el("sim-risk-tier").value = sample.riskTier;
  el("sim-tool").value = sample.tool;
  el("sim-require-approval").checked = sample.requireApproval;
  el("sim-record-audit").checked = sample.recordAudit;
  const resultNode = el("sim-result");
  if (resultNode) resultNode.hidden = true;
  const errorNode = el("sim-error");
  if (errorNode) errorNode.hidden = true;
}

async function runSimulation(event) {
  event.preventDefault();
  const errorNode = el("sim-error");
  const resultNode = el("sim-result");
  const button = el("sim-run");
  errorNode.hidden = true;

  const prompt = el("sim-prompt").value.trim();
  const tool = el("sim-tool").value.trim();
  if (!prompt && !tool) {
    errorNode.textContent = t("simulator.promptRequired");
    errorNode.hidden = false;
    return;
  }
  const payload = {
    prompt: prompt,
    require_approval: el("sim-require-approval").checked,
    record_audit: el("sim-record-audit").checked
  };
  const purpose = el("sim-purpose").value;
  if (purpose) payload.purpose_id = purpose;
  const riskTier = el("sim-risk-tier").value;
  if (riskTier) payload.risk_tier = riskTier;
  if (tool) payload.tool = tool;

  button.disabled = true;
  button.textContent = t("simulator.running");
  try {
    const result = await api("/api/v1/policy/simulate", { method: "POST", body: JSON.stringify(payload) });
    const yes = t("simulator.yes");
    const no = t("simulator.no");
    const verdictClass = result.blocked ? "pill-danger" : result.approval_required ? "pill-warn" : "pill-ok";
    const verdictLabel = result.blocked
      ? t("simulator.blocked")
      : result.approval_required
        ? t("simulator.approvalRequired")
        : t("simulator.allowed");
    const rows = [
      [t("simulator.risk"), `<span class="pill ${riskClass(result.risk_level)}">${esc(riskLabel(result.risk_level))}</span>`],
      [t("simulator.category"), esc(result.category)],
      [t("simulator.ruleIds"), esc((result.rule_ids || []).join(", ") || "–")],
      [t("simulator.legalRefs"), esc((result.legal_references || []).join("; ") || "–")],
      [t("simulator.blocked"), esc(result.blocked ? yes : no)],
      [t("simulator.approvalRequired"), esc(result.approval_required ? yes : no)],
      [t("simulator.redactionCount"), esc(result.pii_redaction_count)],
      [t("simulator.policyVersion"), esc(result.policy_version)]
    ];
    if (result.redacted_prompt_preview) {
      rows.push([t("simulator.redactedPreview"), esc(result.redacted_prompt_preview), true]);
    }
    if (result.tool) {
      rows.push([t("simulator.toolDecision"), esc(`${result.tool}: ${result.tool_decision}${result.tool_reason ? " — " + result.tool_reason : ""}`)]);
    }
    if (result.exceptions_applied && result.exceptions_applied.length) {
      rows.push([t("simulator.exceptions"), esc(result.exceptions_applied.map((item) => `${item.id}: ${item.justification}`).join(" | "))]);
    }
    if (result.transparency_notice) {
      rows.push([t("simulator.notice"), esc(result.transparency_notice)]);
    }
    rows.push([t("simulator.recorded"), esc(result.recorded ? `${yes} (#${result.audit_seq || "–"})` : no)]);

    resultNode.hidden = false;
    resultNode.innerHTML = `
      <div class="ticket-head">
        <h3 style="margin:0;font-size:14px;">${esc(t("simulator.resultTitle"))}</h3>
        <span class="pill ${verdictClass}">${esc(verdictLabel)}</span>
      </div>
      <dl class="facts">${factsHtml(rows)}</dl>`;
  } catch (error) {
    errorNode.textContent = t("error.actionFailed", { detail: error.message });
    errorNode.hidden = false;
  } finally {
    button.disabled = false;
    button.textContent = t("simulator.run");
  }
}

function ticketHtml(ticket, forDrawer = false) {
  const pending = ticket.status === "pending";
  const details = ticket.details && Object.keys(ticket.details).length
    ? `<details${forDrawer ? " open" : ""}><summary class="muted">${esc(t("approvals.details"))}</summary><pre class="details">${esc(
        JSON.stringify(ticket.details, null, 2)
      )}</pre></details>`
    : "";
  const decisionRows = ticket.decided_at
    ? `
      <dt>${esc(t("approvals.decidedBy"))}</dt><dd>${esc(ticket.reviewer_id || "–")}</dd>
      <dt>${esc(t("approvals.decidedAt"))}</dt><dd class="mono">${esc(ticket.decided_at)}</dd>
      <dt>${esc(t("approvals.rationale"))}</dt><dd>${esc(ticket.rationale || "–")}</dd>`
    : "";
  const form = pending
    ? `
      <form class="ticket-form" data-ticket="${esc(ticket.id)}">
        <input name="reviewer" type="text" autocomplete="off" placeholder="${esc(
          t("approvals.reviewerPlaceholder")
        )}" aria-label="${esc(t("approvals.reviewer"))}" required>
        <input name="rationale" type="text" autocomplete="off" placeholder="${esc(
          t("approvals.rationalePlaceholder")
        )}" aria-label="${esc(t("approvals.rationale"))}">
        <div class="ticket-actions">
          <button type="submit" class="button" data-decision="approve">${esc(t("approvals.approve"))}</button>
          <button type="submit" class="button danger" data-decision="reject">${esc(t("approvals.reject"))}</button>
        </div>
        <p class="ticket-form-error" hidden></p>
      </form>`
    : "";
  const facts = `
      <dl class="ticket-facts">
        <dt>${esc(t("auth.tenant"))}</dt><dd class="mono">${esc(ticket.tenant_id || "default")}</dd>
        <dt>${esc(t("approvals.ticket"))}</dt><dd class="mono">${esc(ticket.id)}</dd>
        <dt>${esc(t("approvals.source"))}</dt><dd>${esc(ticket.source)}${ticket.agent_role ? ` · ${esc(ticket.agent_role)}` : ""}</dd>
        <dt>${esc(t("approvals.created"))}</dt><dd class="mono">${esc(ticket.created_at)}</dd>
        ${ticket.purpose_id ? `<dt>${esc(t("simulator.purpose"))}</dt><dd class="mono">${esc(ticket.purpose_id)}</dd>` : ""}
        ${ticket.model ? `<dt>${esc(t("facts.service"))}</dt><dd class="mono">${esc(ticket.model)}</dd>` : ""}
        ${ticket.reason ? `<dt>${esc(t("approvals.rationale"))}</dt><dd>${esc(ticket.reason)}</dd>` : ""}
        ${decisionRows}
      </dl>`;
  if (forDrawer) {
    return `${facts}${details}${form}`;
  }
  return `
    <article class="ticket" data-ticket-id="${esc(ticket.id)}">
      <div class="ticket-head">
        <div>
          <div class="ticket-title">${esc(ticket.action)}</div>
          <div class="mono muted">${esc(ticket.id)}</div>
        </div>
        <div class="ticket-meta">
          <span class="pill ${riskClass(ticket.risk_level)}">${esc(riskLabel(ticket.risk_level))}</span>
          <span class="pill ${statusClass(ticket.status)}">${esc(statusLabel(ticket.status))}</span>
          <span class="pill">${esc(ticket.source)}</span>
        </div>
      </div>
      ${facts}
      ${details}
      <div class="ticket-actions-row">
        <button type="button" class="button ghost" data-open-ticket="${esc(ticket.id)}">${esc(t("approvals.open"))}</button>
      </div>
      ${form}
    </article>`;
}

function openTicketDrawer(ticketId) {
  const ticket = state.tickets[ticketId];
  if (!ticket) return;
  const drawer = el("ticket-drawer");
  el("ticket-drawer-body").innerHTML = ticketHtml(ticket, true);
  drawer.hidden = false;
  drawer.setAttribute("aria-hidden", "false");
}

function closeTicketDrawer() {
  const drawer = el("ticket-drawer");
  drawer.hidden = true;
  drawer.setAttribute("aria-hidden", "true");
  el("ticket-drawer-body").innerHTML = "";
}

async function loadApprovals() {
  const list = el("approval-list");
  const empty = el("approval-empty");
  const params = new URLSearchParams();
  if (state.approvalFilter) params.set("status", state.approvalFilter);
  if (state.approvalRiskFilter) params.set("risk_level", state.approvalRiskFilter);
  params.set("limit", "100");
  try {
    const data = await api(`/api/v1/approvals?${params.toString()}`);
    state.tickets = {};
    data.tickets.forEach((ticket) => {
      state.tickets[ticket.id] = ticket;
    });
    list.innerHTML = data.tickets.map((ticket) => ticketHtml(ticket)).join("");
    empty.hidden = data.tickets.length > 0;
    empty.textContent = t("approvals.empty");
  } catch (error) {
    list.innerHTML = "";
    empty.hidden = false;
    empty.textContent = t("error.loadFailed", { detail: error.message });
  }
}

async function decideTicket(form, decision) {
  const ticketId = form.dataset.ticket;
  const reviewer = form.querySelector('input[name="reviewer"]').value.trim();
  const rationale = form.querySelector('input[name="rationale"]').value.trim();
  const errorNode = form.querySelector(".ticket-form-error");
  errorNode.hidden = true;

  if (!reviewer) {
    errorNode.textContent = t("approvals.reviewerRequired");
    errorNode.hidden = false;
    return;
  }
  if (decision === "reject" && !rationale) {
    errorNode.textContent = t("approvals.rationaleRequired");
    errorNode.hidden = false;
    return;
  }

  const payload = { reviewer_id: reviewer };
  if (rationale) payload.rationale = rationale;
  try {
    const result = await api(
      `/api/v1/approvals/${encodeURIComponent(ticketId)}/${decision === "approve" ? "approve" : "reject"}`,
      { method: "POST", body: JSON.stringify(payload) }
    );
    showToast(result.message || t("toast.decided", { ticket: ticketId }));
    closeTicketDrawer();
    await loadApprovals();
    await loadOverview();
  } catch (error) {
    showToast(t("error.actionFailed", { detail: error.message }), true);
  }
}

async function verifyAudit() {
  const result = el("verify-result");
  result.hidden = false;
  result.className = "result";
  result.textContent = t("badge.loading");
  try {
    const verification = await api("/api/v1/audit/verify");
    if (verification.valid) {
      result.className = "result ok";
      result.textContent = t("reports.verifyOk", {
        events: verification.event_count,
        head: verification.head_hash.slice(0, 16)
      });
    } else {
      result.className = "result fail";
      result.textContent = t("reports.verifyFail", {
        seq: verification.broken_at_seq,
        detail: verification.detail || ""
      });
    }
    await loadOverview();
  } catch (error) {
    result.className = "result fail";
    result.textContent = t("error.loadFailed", { detail: error.message });
  }
}

function parseMetricsText(text) {
  const totals = {};
  for (const line of text.split("\n")) {
    if (!line || line.startsWith("#")) continue;
    const match = line.match(/^([a-zA-Z_:][a-zA-Z0-9_:]*)(\{[^}]*\})?\s+([0-9eE+.-]+)$/);
    if (!match) continue;
    const value = Number(match[3]);
    if (Number.isNaN(value)) continue;
    totals[match[1]] = (totals[match[1]] || 0) + value;
  }
  return totals;
}

function formatNumber(value) {
  if (typeof value !== "number" || Number.isNaN(value)) return "0";
  if (Number.isInteger(value)) return String(value);
  return value.toFixed(2);
}

async function loadMetrics() {
  const target = el("metrics-snapshot");
  target.innerHTML = `<dt>…</dt><dd>${esc(t("badge.loading"))}</dd>`;
  try {
    const response = await fetch("/metrics", { headers: { accept: "text/plain", ...authHeaders() } });
    if (response.status === 401) {
      handleUnauthorized();
      throw new Error(t("error.unauthorized"));
    }
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const totals = parseMetricsText(await response.text());
    const rows = [
      [t("metrics.requests"), totals["aih_http_requests_total"]],
      [t("metrics.compliance"), totals["aih_compliance_requests_total"]],
      [t("metrics.art5"), totals["aih_art5_blocks_total"]],
      [t("metrics.hitlPending"), totals["aih_hitl_pending_tickets"]],
      [t("metrics.hitlDecisions"), totals["aih_hitl_decisions_total"]],
      [t("metrics.piiRedactions"), totals["aih_pii_redactions_total"]],
      [t("metrics.ragVerdicts"), totals["aih_rag_gate_verdicts_total"]],
      [t("metrics.upstreamLatency"), totals["aih_upstream_latency_seconds_count"]],
      [t("metrics.authRejections"), totals["aih_auth_rejections_total"]],
      [t("metrics.rateLimited"), totals["aih_rate_limit_rejections_total"]]
    ];
    target.innerHTML = factsHtml(rows.map(([label, value]) => [label, formatNumber(value)]));
  } catch (error) {
    target.innerHTML = `<dt>${esc(t("reports.metricsTitle"))}</dt><dd>${esc(
      t("reports.metricsUnavailable", { detail: error.message })
    )}</dd>`;
  }
}

function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function downloadFile(path, filename) {
  try {
    showToast(t("reports.downloading"));
    const response = await fetch(path, { headers: { accept: "*/*", ...authHeaders() } });
    if (response.status === 401) {
      handleUnauthorized();
      throw new Error(t("error.unauthorized"));
    }
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    saveBlob(await response.blob(), filename);
    showToast(t("reports.downloadDone", { name: filename }));
  } catch (error) {
    showToast(t("reports.downloadFailed", { detail: error.message }), true);
  }
}

async function downloadBundle() {
  const resultNode = el("bundle-result");
  const button = el("download-bundle");
  resultNode.hidden = false;
  resultNode.className = "result";
  resultNode.textContent = t("reports.bundleDownloading");
  button.disabled = true;
  try {
    const response = await fetch("/api/v1/reports/bundle", {
      headers: { accept: "application/zip", ...authHeaders() }
    });
    if (response.status === 401) {
      handleUnauthorized();
      throw new Error(t("error.unauthorized"));
    }
    if (!response.ok) {
      let detail = `HTTP ${response.status}`;
      try {
        const body = await response.json();
        if (body && body.error && body.error.message) detail = body.error.message;
      } catch (_) {
        detail = `HTTP ${response.status}`;
      }
      throw new Error(detail);
    }
    const blob = await response.blob();
    const disposition = response.headers.get("content-disposition") || "";
    const match = disposition.match(/filename="([^"]+)"/);
    const filename = match ? match[1] : "compliance-evidence-pack.zip";
    saveBlob(blob, filename);
    resultNode.className = "result ok";
    resultNode.textContent = t("reports.bundleDone", { size: (blob.size / 1024).toFixed(1) });
  } catch (error) {
    resultNode.className = "result fail";
    resultNode.textContent = t("error.actionFailed", { detail: error.message });
  } finally {
    button.disabled = false;
  }
}

function showTab(tab) {
  state.tab = tab;
  document.querySelectorAll(".tab").forEach((button) => {
    button.setAttribute("aria-selected", String(button.dataset.tab === tab));
  });
  document.querySelectorAll("[data-panel]").forEach((panel) => {
    panel.hidden = panel.dataset.panel !== tab;
  });
  if (tab === "overview") loadOverview();
  if (tab === "purposes") loadPurposes();
  if (tab === "simulator") loadPurposes();
  if (tab === "approvals") loadApprovals();
}

function bindEvents() {
  document.querySelectorAll("[data-locale]").forEach((button) => {
    button.addEventListener("click", () => {
      state.locale = button.dataset.locale;
      localStorage.setItem("aih-locale", state.locale);
      applyStaticLabels();
      applyTheme();
      if (state.purposes) fillPurposeSelect(state.purposes);
      showTab(state.tab);
    });
  });

  el("theme-toggle").addEventListener("click", () => {
    state.theme = state.theme === "dark" ? "light" : "dark";
    localStorage.setItem("aih-theme", state.theme);
    applyTheme();
  });

  el("refresh").addEventListener("click", () => showTab(state.tab));
  el("verify-audit").addEventListener("click", verifyAudit);
  el("metrics-refresh").addEventListener("click", loadMetrics);
  el("download-bundle").addEventListener("click", downloadBundle);

  el("auth-zone").addEventListener("click", (event) => {
    if (event.target.closest("#signout")) signOut();
    if (event.target.closest("#signin-open")) showSignin();
  });

  el("signin-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = el("api-key-input");
    const key = input.value.trim();
    const errorBox = el("signin-error");
    if (!key) {
      errorBox.textContent = t("auth.invalid");
      errorBox.hidden = false;
      return;
    }
    setKey(key);
    try {
      state.me = await api("/api/v1/auth/me");
      hideSignin();
      renderAuthZone();
      showTab(state.tab);
    } catch (error) {
      setKey("");
      errorBox.textContent = error.message;
      errorBox.hidden = false;
    }
  });

  el("sim-form").addEventListener("submit", runSimulation);
  el("sim-sample").addEventListener("change", applySimSample);

  el("approval-filter").addEventListener("change", (event) => {
    state.approvalFilter = event.target.value;
    loadApprovals();
  });

  el("approval-risk-filter").addEventListener("change", (event) => {
    state.approvalRiskFilter = event.target.value;
    loadApprovals();
  });

  document.querySelectorAll(".tab").forEach((button) => {
    button.addEventListener("click", () => showTab(button.dataset.tab));
  });

  el("approval-list").addEventListener("click", (event) => {
    const opener = event.target.closest("button[data-open-ticket]");
    if (opener) {
      openTicketDrawer(opener.dataset.openTicket);
      return;
    }
    const button = event.target.closest("button[data-decision]");
    if (!button) return;
    const form = button.closest("form[data-ticket]");
    if (!form) return;
    event.preventDefault();
    decideTicket(form, button.dataset.decision);
  });

  el("approval-list").addEventListener("submit", (event) => {
    event.preventDefault();
  });

  el("ticket-drawer").addEventListener("click", (event) => {
    if (event.target === el("ticket-drawer")) {
      closeTicketDrawer();
      return;
    }
    const button = event.target.closest("button[data-decision]");
    if (!button) return;
    const form = button.closest("form[data-ticket]");
    if (!form) return;
    event.preventDefault();
    decideTicket(form, button.dataset.decision);
  });

  el("ticket-drawer").addEventListener("submit", (event) => {
    event.preventDefault();
  });

  el("drawer-close").addEventListener("click", closeTicketDrawer);

  el("signin-modal").addEventListener("click", (event) => {
    if (event.target === el("signin-modal") && state.me) hideSignin();
  });

  document.querySelectorAll("[data-download]").forEach((button) => {
    button.addEventListener("click", () => {
      downloadFile(button.dataset.download, button.dataset.filename || "export.json");
    });
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeTicketDrawer();
  });
}

async function init() {
  applyTheme();
  applyStaticLabels();
  el("approval-filter").value = state.approvalFilter;
  el("approval-risk-filter").value = state.approvalRiskFilter;
  bindEvents();
  try {
    const health = await api("/api/v1/health");
    state.authMode = health.auth_mode || "disabled";
  } catch (_) {
    state.authMode = "disabled";
  }
  if (state.authMode === "required" && !state.apiKey) {
    renderAuthZone();
    showSignin();
    showTab("overview");
    return;
  }
  await loadIdentity();
  showTab(state.tab);
}

document.addEventListener("DOMContentLoaded", init);
