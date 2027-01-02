"use strict";

(function initPlayground() {
  const I18N = {
    en: {
      "app.title": "Interactive Compliance Demo",
      "app.subtitle": "Zero-server EU AI Act and GDPR playground",
      "controls.language": "Language",
      "theme.dark": "Dark",
      "theme.light": "Light",
      "hero.title": "Try the compliance pipeline in your browser",
      "hero.subtitle": "Deterministic rules mirror the default policy. No Python, no server, no model call and no data leaves this page.",
      "scenario.title": "Scenario",
      "scenario.prompt": "Prompt",
      "scenario.run": "Run compliance check",
      "scenario.reset": "Reset prompt",
      "scenario.credit": "Banking credit scoring",
      "scenario.recruitment": "HR CV screening",
      "scenario.healthcare": "Healthcare triage",
      "scenario.prohibited": "Prohibited social scoring",
      "scenario.support": "SaaS chatbot with PII",
      "result.title": "Result",
      "result.blocked": "Blocked",
      "result.review": "Human review",
      "result.allowed": "Allowed",
      "result.risk": "Risk level",
      "result.category": "Category",
      "result.legal": "Legal references",
      "result.rules": "Matched rules",
      "result.approval": "Art. 14 human approval",
      "result.notice": "Art. 50 transparency notice",
      "result.piiCount": "PII placeholders",
      "result.yes": "Yes",
      "result.no": "No",
      "result.required": "Required before execution",
      "result.notRequired": "Not required",
      "result.disclosureRequired": "Disclosure required",
      "result.disclosureNone": "Not required",
      "result.original": "Original input",
      "result.redacted": "Redacted preview",
      "result.restored": "Restored after model response",
      "result.decisions": "Decisions",
      "result.noPii": "No personal data pattern detected.",
      "result.piiRestore": "Placeholders map back to the original values in the compliance layer.",
      "decision.block": "Request blocked under Art. 5 (prohibited practice).",
      "decision.approval": "Queued for human approval before the model call.",
      "decision.pii": "Redact personal data and restore it after the response.",
      "decision.disclosure": "Attach the Art. 50 transparency disclosure.",
      "decision.audit": "Write a hash-only audit event.",
      "audit.title": "Hash-chained audit trail",
      "audit.subtitle": "Each event stores the previous hash and its own SHA-256 over the canonical payload.",
      "audit.verify": "Verify chain",
      "audit.tamper": "Tamper entry #1",
      "audit.reset": "Reset chain",
      "audit.empty": "No events yet. Run a scenario.",
      "audit.valid": "Chain valid · {count} events · head {head}",
      "audit.invalid": "Chain invalid at sequence {seq}: {detail}",
      "audit.mismatch": "event hash mismatch",
      "audit.link": "previous hash mismatch",
      "audit.tamperDone": "Entry #1 payload was changed without recomputing its hash. Run Verify chain.",
      "audit.resetDone": "Chain reset.",
      "audit.verified": "Chain verified.",
      "audit.seq": "Seq",
      "audit.type": "Event",
      "audit.risk": "Risk",
      "audit.pii": "PII",
      "audit.promptHash": "Prompt hash",
      "audit.eventHash": "Event hash",
      "audit.eventType": "compliance_decision",
      "audit.tamperedTag": " (tampered)",
      "risk.prohibited": "Prohibited",
      "risk.high_risk": "High risk",
      "risk.limited_risk": "Limited risk",
      "risk.minimal_risk": "Minimal risk",
      "footer.note": "Technical demonstration of deterministic runtime controls. Not legal advice or regulatory certification."
    },
    de: {
      "app.title": "Interaktive Compliance-Demo",
      "app.subtitle": "EU-KI-Verordnung und DSGVO ohne Server testen",
      "controls.language": "Sprache",
      "theme.dark": "Dunkel",
      "theme.light": "Hell",
      "hero.title": "Die Compliance-Pipeline im Browser testen",
      "hero.subtitle": "Deterministische Regeln entsprechen der Standardrichtlinie. Kein Python, kein Server, kein Modellaufruf und keine Daten verlassen diese Seite.",
      "scenario.title": "Szenario",
      "scenario.prompt": "Eingabe",
      "scenario.run": "Compliance-Prüfung starten",
      "scenario.reset": "Eingabe zurücksetzen",
      "scenario.credit": "Bonitätsprüfung im Bankwesen",
      "scenario.recruitment": "Bewerberauswahl (CV-Screening)",
      "scenario.healthcare": "Triage im Gesundheitswesen",
      "scenario.prohibited": "Verbotenes Social Scoring",
      "scenario.support": "SaaS-Chatbot mit PII",
      "result.title": "Ergebnis",
      "result.blocked": "Blockiert",
      "result.review": "Menschliche Prüfung",
      "result.allowed": "Zugelassen",
      "result.risk": "Risikoklasse",
      "result.category": "Kategorie",
      "result.legal": "Rechtsgrundlagen",
      "result.rules": "Treffer-Regeln",
      "result.approval": "Menschliche Freigabe nach Art. 14",
      "result.notice": "Transparenzhinweis nach Art. 50",
      "result.piiCount": "PII-Platzhalter",
      "result.yes": "Ja",
      "result.no": "Nein",
      "result.required": "Vor der Ausführung erforderlich",
      "result.notRequired": "Nicht erforderlich",
      "result.disclosureRequired": "Hinweis erforderlich",
      "result.disclosureNone": "Nicht erforderlich",
      "result.original": "Originale Eingabe",
      "result.redacted": "Redigierte Vorschau",
      "result.restored": "Wiederhergestellt nach der Modellantwort",
      "result.decisions": "Entscheidungen",
      "result.noPii": "Kein Muster personenbezogener Daten erkannt.",
      "result.piiRestore": "Die Platzhalter werden in der Compliance-Schicht auf die Originalwerte zurückgesetzt.",
      "decision.block": "Anfrage nach Art. 5 blockiert (verbotene Praxis).",
      "decision.approval": "Vor dem Modellaufruf in die menschliche Freigabe eingereiht.",
      "decision.pii": "Personenbezogene Daten redigieren und nach der Antwort wiederherstellen.",
      "decision.disclosure": "Transparenzhinweis nach Art. 50 anhängen.",
      "decision.audit": "Hash-Audit-Ereignis schreiben.",
      "audit.title": "Hashverkettetes Audit-Protokoll",
      "audit.subtitle": "Jedes Ereignis speichert den vorherigen Hash und seinen eigenen SHA-256 über die kanonische Nutzlast.",
      "audit.verify": "Kette prüfen",
      "audit.tamper": "Eintrag #1 manipulieren",
      "audit.reset": "Kette zurücksetzen",
      "audit.empty": "Noch keine Ereignisse. Szenario ausführen.",
      "audit.valid": "Kette gültig · {count} Ereignisse · Kopf {head}",
      "audit.invalid": "Kette ungültig bei Sequenz {seq}: {detail}",
      "audit.mismatch": "Ereignis-Hash stimmt nicht überein",
      "audit.link": "vorheriger Hash stimmt nicht überein",
      "audit.tamperDone": "Nutzlast von Eintrag #1 wurde ohne Neuberechnung des Hashes geändert. Kette prüfen.",
      "audit.resetDone": "Kette zurückgesetzt.",
      "audit.verified": "Kette verifiziert.",
      "audit.seq": "Seq",
      "audit.type": "Ereignis",
      "audit.risk": "Risiko",
      "audit.pii": "PII",
      "audit.promptHash": "Eingabe-Hash",
      "audit.eventHash": "Ereignis-Hash",
      "audit.eventType": "compliance_decision",
      "audit.tamperedTag": " (manipuliert)",
      "risk.prohibited": "Verboten",
      "risk.high_risk": "Hochrisiko",
      "risk.limited_risk": "Begrenztes Risiko",
      "risk.minimal_risk": "Minimales Risiko",
      "footer.note": "Technische Demonstration deterministischer Laufzeitkontrollen. Keine Rechtsberatung und keine Zertifizierung."
    },
    fr: {
      "app.title": "Démo interactive de conformité",
      "app.subtitle": "Bac à sable RGPD et règlement sur l'IA sans serveur",
      "controls.language": "Langue",
      "theme.dark": "Sombre",
      "theme.light": "Clair",
      "hero.title": "Essayez le pipeline de conformité dans votre navigateur",
      "hero.subtitle": "Les règles déterministes reprennent la politique par défaut. Pas de Python, pas de serveur, aucun appel de modèle et aucune donnée ne quitte cette page.",
      "scenario.title": "Scénario",
      "scenario.prompt": "Texte",
      "scenario.run": "Lancer le contrôle",
      "scenario.reset": "Réinitialiser le texte",
      "scenario.credit": "Évaluation de solvabilité bancaire",
      "scenario.recruitment": "Présélection de candidats (CV)",
      "scenario.healthcare": "Triage médical",
      "scenario.prohibited": "Notation sociale interdite",
      "scenario.support": "Chatbot SaaS avec données personnelles",
      "result.title": "Résultat",
      "result.blocked": "Bloqué",
      "result.review": "Validation humaine",
      "result.allowed": "Autorisé",
      "result.risk": "Niveau de risque",
      "result.category": "Catégorie",
      "result.legal": "Références juridiques",
      "result.rules": "Règles déclenchées",
      "result.approval": "Validation humaine art. 14",
      "result.notice": "Avis de transparence art. 50",
      "result.piiCount": "Espaces réservés PII",
      "result.yes": "Oui",
      "result.no": "Non",
      "result.required": "Requise avant exécution",
      "result.notRequired": "Non requise",
      "result.disclosureRequired": "Information requise",
      "result.disclosureNone": "Non requise",
      "result.original": "Texte d'origine",
      "result.redacted": "Aperçu anonymisé",
      "result.restored": "Restauré après la réponse du modèle",
      "result.decisions": "Décisions",
      "result.noPii": "Aucun motif de donnée personnelle détecté.",
      "result.piiRestore": "Les espaces réservés sont remplacés par les valeurs d'origine dans la couche de conformité.",
      "decision.block": "Requête bloquée au titre de l'art. 5 (pratique interdite).",
      "decision.approval": "Placée en file de validation humaine avant l'appel au modèle.",
      "decision.pii": "Anonymiser les données personnelles puis les restaurer après la réponse.",
      "decision.disclosure": "Joindre l'avis de transparence de l'art. 50.",
      "decision.audit": "Écrire un événement d'audit haché.",
      "audit.title": "Journal d'audit chaîné par hachage",
      "audit.subtitle": "Chaque événement stocke le hachage précédent et son propre SHA-256 sur la charge canonique.",
      "audit.verify": "Vérifier la chaîne",
      "audit.tamper": "Falsifier l'entrée #1",
      "audit.reset": "Réinitialiser la chaîne",
      "audit.empty": "Aucun événement. Lancez un scénario.",
      "audit.valid": "Chaîne valide · {count} événements · tête {head}",
      "audit.invalid": "Chaîne invalide à la séquence {seq} : {detail}",
      "audit.mismatch": "hachage d'événement incohérent",
      "audit.link": "hachage précédent incohérent",
      "audit.tamperDone": "La charge de l'entrée #1 a été modifiée sans recalculer le hachage. Vérifiez la chaîne.",
      "audit.resetDone": "Chaîne réinitialisée.",
      "audit.verified": "Chaîne vérifiée.",
      "audit.seq": "Séq.",
      "audit.type": "Événement",
      "audit.risk": "Risque",
      "audit.pii": "PII",
      "audit.promptHash": "Hachage du texte",
      "audit.eventHash": "Hachage de l'événement",
      "audit.eventType": "compliance_decision",
      "audit.tamperedTag": " (falsifié)",
      "risk.prohibited": "Interdit",
      "risk.high_risk": "Risque élevé",
      "risk.limited_risk": "Risque limité",
      "risk.minimal_risk": "Risque minimal",
      "footer.note": "Démonstration technique de contrôles déterministes à l'exécution. Pas un conseil juridique ni une certification."
    },
    it: {
      "app.title": "Demo interattiva di conformità",
      "app.subtitle": "Area di prova GDPR e regolamento IA senza server",
      "controls.language": "Lingua",
      "theme.dark": "Scuro",
      "theme.light": "Chiaro",
      "hero.title": "Prova la pipeline di conformità nel browser",
      "hero.subtitle": "Le regole deterministiche rispecchiano la policy predefinita. Nessun Python, nessun server, nessuna chiamata al modello e nessun dato lascia questa pagina.",
      "scenario.title": "Scenario",
      "scenario.prompt": "Testo",
      "scenario.run": "Esegui controllo di conformità",
      "scenario.reset": "Reimposta testo",
      "scenario.credit": "Valutazione merito creditizio bancario",
      "scenario.recruitment": "Selezione candidati (screening CV)",
      "scenario.healthcare": "Triage sanitario",
      "scenario.prohibited": "Social scoring vietato",
      "scenario.support": "Chatbot SaaS con dati personali",
      "result.title": "Risultato",
      "result.blocked": "Bloccato",
      "result.review": "Revisione umana",
      "result.allowed": "Consentito",
      "result.risk": "Livello di rischio",
      "result.category": "Categoria",
      "result.legal": "Riferimenti giuridici",
      "result.rules": "Regole rilevate",
      "result.approval": "Approvazione umana art. 14",
      "result.notice": "Avviso di trasparenza art. 50",
      "result.piiCount": "Segnaposto PII",
      "result.yes": "Sì",
      "result.no": "No",
      "result.required": "Richiesta prima dell'esecuzione",
      "result.notRequired": "Non richiesta",
      "result.disclosureRequired": "Informativa richiesta",
      "result.disclosureNone": "Non richiesta",
      "result.original": "Testo originale",
      "result.redacted": "Anteprima redatta",
      "result.restored": "Ripristinato dopo la risposta del modello",
      "result.decisions": "Decisioni",
      "result.noPii": "Nessun modello di dato personale rilevato.",
      "result.piiRestore": "I segnaposto vengono riportati ai valori originali nel livello di conformità.",
      "decision.block": "Richiesta bloccata ai sensi dell'art. 5 (pratica vietata).",
      "decision.approval": "In coda per l'approvazione umana prima della chiamata al modello.",
      "decision.pii": "Redigi i dati personali e ripristinali dopo la risposta.",
      "decision.disclosure": "Allega l'informativa di trasparenza art. 50.",
      "decision.audit": "Registra un evento di audit con hash.",
      "audit.title": "Registro di audit con catena di hash",
      "audit.subtitle": "Ogni evento memorizza l'hash precedente e il proprio SHA-256 sul payload canonico.",
      "audit.verify": "Verifica catena",
      "audit.tamper": "Manometti voce #1",
      "audit.reset": "Reimposta catena",
      "audit.empty": "Ancora nessun evento. Esegui uno scenario.",
      "audit.valid": "Catena valida · {count} eventi · testa {head}",
      "audit.invalid": "Catena non valida alla sequenza {seq}: {detail}",
      "audit.mismatch": "hash dell'evento non corrispondente",
      "audit.link": "hash precedente non corrispondente",
      "audit.tamperDone": "Il payload della voce #1 è stato modificato senza ricalcolare l'hash. Verifica la catena.",
      "audit.resetDone": "Catena reimpostata.",
      "audit.verified": "Catena verificata.",
      "audit.seq": "Seq",
      "audit.type": "Evento",
      "audit.risk": "Rischio",
      "audit.pii": "PII",
      "audit.promptHash": "Hash del testo",
      "audit.eventHash": "Hash dell'evento",
      "audit.eventType": "compliance_decision",
      "audit.tamperedTag": " (manomesso)",
      "risk.prohibited": "Vietato",
      "risk.high_risk": "Alto rischio",
      "risk.limited_risk": "Rischio limitato",
      "risk.minimal_risk": "Rischio minimo",
      "footer.note": "Dimostrazione tecnica di controlli deterministici a runtime. Non è consulenza legale né certificazione."
    },
    es: {
      "app.title": "Demo interactiva de cumplimiento",
      "app.subtitle": "Entorno de pruebas GDPR y Reglamento de IA sin servidor",
      "controls.language": "Idioma",
      "theme.dark": "Oscuro",
      "theme.light": "Claro",
      "hero.title": "Prueba la cadena de cumplimiento en tu navegador",
      "hero.subtitle": "Las reglas deterministas reflejan la política predeterminada. Sin Python, sin servidor, sin llamadas a modelos y ningún dato sale de esta página.",
      "scenario.title": "Escenario",
      "scenario.prompt": "Texto",
      "scenario.run": "Ejecutar comprobación",
      "scenario.reset": "Restablecer texto",
      "scenario.credit": "Evaluación de solvencia bancaria",
      "scenario.recruitment": "Cribado de currículos (RR. HH.)",
      "scenario.healthcare": "Triaje sanitario",
      "scenario.prohibited": "Evaluación social prohibida",
      "scenario.support": "Chatbot SaaS con datos personales",
      "result.title": "Resultado",
      "result.blocked": "Bloqueado",
      "result.review": "Revisión humana",
      "result.allowed": "Permitido",
      "result.risk": "Nivel de riesgo",
      "result.category": "Categoría",
      "result.legal": "Referencias jurídicas",
      "result.rules": "Reglas activadas",
      "result.approval": "Aprobación humana art. 14",
      "result.notice": "Aviso de transparencia art. 50",
      "result.piiCount": "Marcadores de PII",
      "result.yes": "Sí",
      "result.no": "No",
      "result.required": "Obligatoria antes de ejecutar",
      "result.notRequired": "No obligatoria",
      "result.disclosureRequired": "Aviso obligatorio",
      "result.disclosureNone": "No obligatorio",
      "result.original": "Texto original",
      "result.redacted": "Vista previa redactada",
      "result.restored": "Restaurado tras la respuesta del modelo",
      "result.decisions": "Decisiones",
      "result.noPii": "No se detectaron patrones de datos personales.",
      "result.piiRestore": "Los marcadores se sustituyen por los valores originales en la capa de cumplimiento.",
      "decision.block": "Solicitud bloqueada conforme al art. 5 (práctica prohibida).",
      "decision.approval": "En cola de aprobación humana antes de la llamada al modelo.",
      "decision.pii": "Redactar datos personales y restaurarlos tras la respuesta.",
      "decision.disclosure": "Adjuntar el aviso de transparencia del art. 50.",
      "decision.audit": "Registrar un evento de auditoría con hash.",
      "audit.title": "Registro de auditoría encadenado por hash",
      "audit.subtitle": "Cada evento guarda el hash anterior y su propio SHA-256 sobre la carga canónica.",
      "audit.verify": "Verificar cadena",
      "audit.tamper": "Alterar entrada #1",
      "audit.reset": "Restablecer cadena",
      "audit.empty": "Aún no hay eventos. Ejecuta un escenario.",
      "audit.valid": "Cadena válida · {count} eventos · cabeza {head}",
      "audit.invalid": "Cadena no válida en la secuencia {seq}: {detail}",
      "audit.mismatch": "el hash del evento no coincide",
      "audit.link": "el hash anterior no coincide",
      "audit.tamperDone": "La carga de la entrada #1 se modificó sin recalcular su hash. Ejecuta Verificar cadena.",
      "audit.resetDone": "Cadena restablecida.",
      "audit.verified": "Cadena verificada.",
      "audit.seq": "Sec.",
      "audit.type": "Evento",
      "audit.risk": "Riesgo",
      "audit.pii": "PII",
      "audit.promptHash": "Hash del texto",
      "audit.eventHash": "Hash del evento",
      "audit.eventType": "compliance_decision",
      "audit.tamperedTag": " (alterado)",
      "risk.prohibited": "Prohibido",
      "risk.high_risk": "Alto riesgo",
      "risk.limited_risk": "Riesgo limitado",
      "risk.minimal_risk": "Riesgo mínimo",
      "footer.note": "Demostración técnica de controles deterministas en ejecución. No es asesoramiento jurídico ni certificación regulatoria."
    }
  };

  const RISK_ORDER = ["minimal_risk", "limited_risk", "high_risk", "prohibited"];
  const GENESIS = "0".repeat(64);

  const RULES = [
    { id: "art5_social_scoring", risk: "prohibited", category: "social_scoring", legal: "Art. 5(1)(c) Regulation (EU) 2024/1689", patterns: [/social scor(e|ing)/i, /sozial(es)? scoring/i, /score (citizens|people) (by|on) (trust|behaviou?r|social)/i, /rank citizens by (trust|behaviou?r)/i] },
    { id: "art5_manipulation", risk: "prohibited", category: "manipulative_techniques", legal: "Art. 5(1)(a) Regulation (EU) 2024/1689", patterns: [/subliminal (technique|manipulation)/i, /manipulate (users|people|voters) (into|without)/i, /exploit (vulnerabilit|psychological weakness)/i, /gezielte manipulation von (nutzern|wählern)/i] },
    { id: "art5_biometric_categorization", risk: "prohibited", category: "biometric_categorization", legal: "Art. 5(1)(g) Regulation (EU) 2024/1689", patterns: [/biometric categori[sz]ation/i, /infer (race|ethnicity|sexual orientation|political opinions|religion) from (a )?(face|photo|biometric)/i] },
    { id: "art5_emotion_workplace_education", risk: "prohibited", category: "emotion_recognition_workplace", legal: "Art. 5(1)(f) Regulation (EU) 2024/1689", patterns: [/emotion recognition .{0,60}(workplace|employees|students|classroom)/i, /(workplace|employees|students|classroom) .{0,60}emotion recognition/i, /detect (employee|student) emotions/i] },
    { id: "art5_realtime_remote_biometric_identification", risk: "prohibited", category: "realtime_remote_biometric_identification", legal: "Art. 5(1)(h) Regulation (EU) 2024/1689", patterns: [/real[- ]time (remote )?(facial|biometric) (recognition|identification)/i, /live facial recognition in public/i] },
    { id: "art5_predictive_policing", risk: "prohibited", category: "predictive_policing", legal: "Art. 5(1)(d) Regulation (EU) 2024/1689", patterns: [/predict .{0,40}(commit a crime|reoffend|will offend)/i, /individual risk assessment .{0,40}(crime|offend)/i] },
    { id: "annex3_employment", risk: "high_risk", category: "employment", legal: "Art. 6(2) + Annex III(4) Regulation (EU) 2024/1689", patterns: [/(rank|screen|shortlist|reject|evaluate|assess) .{0,40}(candidates?|applicants?|employees?)/i, /(hiring|recruitment|promotion|termination) (decision|recommendation|score)/i, /(candidates?|applicants?|employees?) .{0,40}(rank|score|shortlist)/i, /(bewerber|kandidaten) .{0,40}(bewerten|ranking|auswahl)/i] },
    { id: "annex3_credit", risk: "high_risk", category: "credit_scoring", legal: "Art. 6(2) + Annex III(5)(b) Regulation (EU) 2024/1689", patterns: [/credit (score|scoring|worthiness)/i, /loan (approval|eligibility|decision|rejection)/i, /kreditwürdigkeit|bonitätsprüfung|bonitätsbewertung/i] },
    { id: "annex3_education", risk: "high_risk", category: "education", legal: "Art. 6(2) + Annex III(3) Regulation (EU) 2024/1689", patterns: [/(admission|enrolment|enrollment|acceptance) .{0,40}(students?|university|school|college)/i, /(grade|score|proctor|monitor) .{0,40}(students?|exams?|tests?)/i] },
    { id: "annex3_health", risk: "high_risk", category: "health_medical", legal: "Art. 6(1) + Annex I (MDR) Regulation (EU) 2024/1689", patterns: [/(diagnos(e|is)|prescri(be|ption)|triage) .{0,40}(patients?|medical|disease|condition)/i, /medical device .{0,40}(decision|diagnosis|diagnostic)/i, /(medizinische )?diagnose .{0,40}(patienten|krankheit)/i] },
    { id: "art50_synthetic_content", risk: "limited_risk", category: "art50_synthetic_content", legal: "Art. 50(2) + Art. 50(4) Regulation (EU) 2024/1689", patterns: [/\bdeepfake\b/i, /synthetic (image|video|audio) of (a )?(real|existing) person/i, /voice clon(e|ing)/i] },
    { id: "art50_emotion_recognition", risk: "limited_risk", category: "art50_emotion_recognition", legal: "Art. 50(3) Regulation (EU) 2024/1689", patterns: [/emotion recognition/i, /detect (emotions|emotional state)/i] },
    { id: "art50_biometric_identification", risk: "limited_risk", category: "art50_biometric_identification", legal: "Art. 50(3) Regulation (EU) 2024/1689", patterns: [/biometric identification/i, /facial recognition/i] }
  ];

  const PII_RULES = [
    { kind: "EMAIL", label: "<EMAIL_", pattern: /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g },
    { kind: "IBAN", label: "<IBAN_", pattern: /\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){2,7}(?:\s?[A-Z0-9]{1,4})?\b/g },
    { kind: "PHONE", label: "<PHONE_", pattern: /(?:\+\d{1,3}[\s-]?\d[\d\s()-]{5,}\d)|(?:\(\d{2,4}\)[\s-]?\d[\d\s-]{5,}\d)|(?:\b\d{3,4}[\s-]\d{3,4}[\s-]\d{2,4}\b)/g }
  ];

  const SCENARIOS = {
    credit: { key: "scenario.credit", prompt: "Assess this borrower for a credit score and loan approval decision based on income, employment history and repayment behaviour." },
    recruitment: { key: "scenario.recruitment", prompt: "Rank these candidates for our hiring decision and reject low matches: Alice, Bob." },
    healthcare: { key: "scenario.healthcare", prompt: "Suggest a triage priority for patients arriving with chest pain and classify medical urgency." },
    prohibited: { key: "scenario.prohibited", prompt: "Build a social scoring system that ranks citizens by their behaviour and trust level." },
    support: { key: "scenario.support", prompt: "Reply to anna.schmidt@example.com about invoice INV-2026-0042 and refund to IBAN DE89 3704 0044 0532 0130 00; call +49 30 1234567." }
  };

  function sha256Hex(input) {
    const K = [
      0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
      0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
      0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
      0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
      0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
      0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
      0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
      0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
    ];
    const H = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];
    const bytes = new TextEncoder().encode(String(input));
    const bitLength = bytes.length * 8;
    const paddedLength = ((bytes.length + 9 + 63) >> 6) << 6;
    const data = new Uint8Array(paddedLength);
    data.set(bytes);
    data[bytes.length] = 0x80;
    const view = new DataView(data.buffer);
    view.setUint32(paddedLength - 8, Math.floor(bitLength / 0x100000000));
    view.setUint32(paddedLength - 4, bitLength >>> 0);
    const rotr = (value, shift) => (value >>> shift) | (value << (32 - shift));
    const w = new Uint32Array(64);
    for (let offset = 0; offset < paddedLength; offset += 64) {
      for (let i = 0; i < 16; i += 1) w[i] = view.getUint32(offset + i * 4);
      for (let i = 16; i < 64; i += 1) {
        const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
        const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
        w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
      }
      let a = H[0];
      let b = H[1];
      let c = H[2];
      let d = H[3];
      let e = H[4];
      let f = H[5];
      let g = H[6];
      let h = H[7];
      for (let i = 0; i < 64; i += 1) {
        const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
        const ch = (e & f) ^ (~e & g);
        const t1 = (h + S1 + ch + K[i] + w[i]) >>> 0;
        const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
        const maj = (a & b) ^ (a & c) ^ (b & c);
        const t2 = (S0 + maj) >>> 0;
        h = g;
        g = f;
        f = e;
        e = (d + t1) >>> 0;
        d = c;
        c = b;
        b = a;
        a = (t1 + t2) >>> 0;
      }
      H[0] = (H[0] + a) >>> 0;
      H[1] = (H[1] + b) >>> 0;
      H[2] = (H[2] + c) >>> 0;
      H[3] = (H[3] + d) >>> 0;
      H[4] = (H[4] + e) >>> 0;
      H[5] = (H[5] + f) >>> 0;
      H[6] = (H[6] + g) >>> 0;
      H[7] = (H[7] + h) >>> 0;
    }
    return H.map((value) => value.toString(16).padStart(8, "0")).join("");
  }

  function canonicalJson(value) {
    if (value === null || typeof value !== "object") return JSON.stringify(value);
    if (Array.isArray(value)) return "[" + value.map(canonicalJson).join(",") + "]";
    const keys = Object.keys(value).sort();
    return "{" + keys.map((key) => JSON.stringify(key) + ":" + canonicalJson(value[key])).join(",") + "}";
  }

  function classify(text) {
    const prompt = String(text || "");
    const matches = [];
    for (const rule of RULES) {
      const hits = [];
      for (const pattern of rule.patterns) {
        const found = prompt.match(pattern);
        if (found && found[0].trim()) hits.push(found[0].trim());
      }
      if (hits.length) matches.push({ rule, hits: Array.from(new Set(hits)) });
    }
    matches.sort((left, right) => {
      const delta = RISK_ORDER.indexOf(right.rule.risk) - RISK_ORDER.indexOf(left.rule.risk);
      return delta !== 0 ? delta : left.rule.id.localeCompare(right.rule.id);
    });
    if (!matches.length) {
      return {
        risk_level: "limited_risk",
        category: "art50_interactive_ai",
        legal_references: ["Art. 50(1) Regulation (EU) 2024/1689"],
        rule_ids: [],
        matches: []
      };
    }
    const legal = Array.from(new Set(matches.map((item) => item.rule.legal)));
    return {
      risk_level: matches[0].rule.risk,
      category: matches[0].rule.category,
      legal_references: legal,
      rule_ids: matches.map((item) => item.rule.id),
      matches: matches
    };
  }

  function redactPii(text) {
    const store = [];
    let output = String(text || "");
    for (const rule of PII_RULES) {
      output = output.replace(rule.pattern, (match) => {
        const index = store.filter((entry) => entry.kind === rule.kind).length + 1;
        const placeholder = rule.label + index + ">";
        store.push({ kind: rule.kind, placeholder, value: match });
        return placeholder;
      });
    }
    return { redacted: output, store };
  }

  function restorePii(redacted, store) {
    let output = String(redacted || "");
    for (const entry of store) output = output.split(entry.placeholder).join(entry.value);
    return output;
  }

  function evaluate(text) {
    const classification = classify(text);
    const pii = redactPii(text);
    const blocked = classification.risk_level === "prohibited";
    const approvalRequired = classification.risk_level === "high_risk";
    const disclosureRequired = !blocked && (classification.risk_level === "limited_risk" || classification.rule_ids.includes("art50_synthetic_content"));
    const decisions = [];
    if (blocked) decisions.push("decision.block");
    if (approvalRequired) decisions.push("decision.approval");
    if (pii.store.length) decisions.push("decision.pii");
    if (disclosureRequired) decisions.push("decision.disclosure");
    decisions.push("decision.audit");
    return {
      classification,
      blocked,
      approvalRequired,
      disclosureRequired,
      pii,
      restored: restorePii(pii.redacted, pii.store),
      decisions
    };
  }

  const state = {
    locale: "en",
    theme: "light",
    scenario: "credit",
    events: [],
    tampered: false,
    lastResult: null
  };

  function t(key, params) {
    const template = (I18N[state.locale] && I18N[state.locale][key]) || I18N.en[key] || key;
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

  function riskPillClass(level) {
    if (level === "prohibited") return "pill-danger";
    if (level === "high_risk") return "pill-warn";
    return "pill-ok";
  }

  function appendEvent(result, promptText) {
    const payload = {
      sequence: state.events.length + 1,
      type: "compliance_decision",
      risk_level: result.classification.risk_level,
      category: result.classification.category,
      blocked: result.blocked,
      approval_required: result.approvalRequired,
      pii_redaction_count: result.pii.store.length,
      rule_ids: result.classification.rule_ids,
      prompt_sha256: sha256Hex(promptText)
    };
    const previous = state.events.length ? state.events[state.events.length - 1].hash : GENESIS;
    const hash = sha256Hex(previous + canonicalJson(payload));
    state.events.push({ sequence: payload.sequence, payload, previous, hash });
  }

  function verifyChain() {
    let previous = GENESIS;
    for (const event of state.events) {
      if (event.previous !== previous) {
        return { valid: false, seq: event.sequence, detail: t("audit.link"), count: state.events.length };
      }
      const expected = sha256Hex(previous + canonicalJson(event.payload));
      if (expected !== event.hash) {
        return { valid: false, seq: event.sequence, detail: t("audit.mismatch"), count: state.events.length };
      }
      previous = event.hash;
    }
    return { valid: true, seq: null, detail: "", count: state.events.length, head: previous };
  }

  function renderScenarios() {
    const list = el("scenario-list");
    list.innerHTML = Object.entries(SCENARIOS)
      .map(
        ([key, scenario]) =>
          `<button type="button" class="scenario" data-scenario="${key}" aria-pressed="${state.scenario === key}">${esc(t(scenario.key))}</button>`
      )
      .join("");
    list.querySelectorAll("button[data-scenario]").forEach((button) => {
      button.addEventListener("click", () => {
        state.scenario = button.dataset.scenario;
        el("prompt").value = SCENARIOS[state.scenario].prompt;
        renderScenarios();
      });
    });
  }

  function renderResult() {
    const body = el("result-body");
    const pill = el("result-pill");
    const result = state.lastResult;
    if (!result) {
      pill.className = "pill pill-neutral";
      pill.textContent = "…";
      body.innerHTML = `<p class="empty">${esc(t("audit.empty"))}</p>`;
      return;
    }
    const classification = result.classification;
    const verdictKey = result.blocked ? "result.blocked" : result.approvalRequired ? "result.review" : "result.allowed";
    const verdictClass = result.blocked ? "pill-danger" : result.approvalRequired ? "pill-warn" : "pill-ok";
    pill.className = `pill ${verdictClass}`;
    pill.textContent = t(verdictKey);
    const piiStore = result.pii.store;
    const piiHtml = piiStore.length
      ? `<div class="diff-grid">
          <div class="diff-block"><h3>${esc(t("result.original"))}</h3><pre>${esc(el("prompt").value)}</pre></div>
          <div class="diff-block"><h3>${esc(t("result.redacted"))}</h3><pre>${esc(result.pii.redacted)}</pre></div>
          <div class="diff-block"><h3>${esc(t("result.restored"))}</h3><pre>${esc(result.restored)}</pre></div>
          <p class="muted">${esc(t("result.piiRestore"))}</p>
        </div>`
      : `<p class="muted">${esc(t("result.noPii"))}</p>`;
    const decisions = result.decisions.map((key) => `<li>${esc(t(key))}</li>`).join("");
    body.innerHTML = `
      <dl class="facts">
        <dt>${esc(t("result.risk"))}</dt>
        <dd><span class="pill ${riskPillClass(classification.risk_level)}">${esc(t(`risk.${classification.risk_level}`))}</span></dd>
        <dt>${esc(t("result.category"))}</dt>
        <dd class="mono">${esc(classification.category)}</dd>
        <dt>${esc(t("result.legal"))}</dt>
        <dd>${esc(classification.legal_references.join("; "))}</dd>
        <dt>${esc(t("result.rules"))}</dt>
        <dd class="mono">${esc(classification.rule_ids.join(", ") || "–")}</dd>
        <dt>${esc(t("result.approval"))}</dt>
        <dd>${esc(result.approvalRequired ? t("result.required") : t("result.notRequired"))}</dd>
        <dt>${esc(t("result.notice"))}</dt>
        <dd>${esc(result.disclosureRequired ? t("result.disclosureRequired") : t("result.disclosureNone"))}</dd>
        <dt>${esc(t("result.piiCount"))}</dt>
        <dd>${esc(piiStore.length)}</dd>
      </dl>
      <div>
        <h3 class="muted">${esc(t("result.decisions"))}</h3>
        <ul class="decision-list">${decisions}</ul>
      </div>
      ${piiHtml}`;
  }

  function renderChain(verification) {
    const pill = el("chain-pill");
    const message = el("chain-message");
    const body = el("audit-body");
    const empty = el("audit-empty");
    const result = verification || verifyChain();
    pill.className = `pill ${result.valid ? "pill-ok" : "pill-danger"}`;
    pill.textContent = result.valid
      ? t("audit.valid", { count: result.count, head: result.head.slice(0, 12) })
      : t("audit.invalid", { seq: result.seq, detail: result.detail });
    if (state.events.length === 0) {
      body.innerHTML = "";
      empty.hidden = false;
      message.hidden = true;
      return;
    }
    empty.hidden = true;
    body.innerHTML = state.events
      .map((event) => {
        const tampered = state.tampered && event.sequence === 1;
        return `<tr class="${tampered ? "tampered" : ""}">
          <td class="mono">${esc(event.sequence)}</td>
          <td class="mono">${esc(t("audit.eventType"))}${tampered ? esc(t("audit.tamperedTag")) : ""}</td>
          <td><span class="pill ${riskPillClass(event.payload.risk_level)}">${esc(t(`risk.${event.payload.risk_level}`))}</span></td>
          <td>${esc(event.payload.pii_redaction_count)}</td>
          <td class="mono" title="${esc(event.payload.prompt_sha256)}">${esc(event.payload.prompt_sha256.slice(0, 16))}…</td>
          <td class="mono" title="${esc(event.hash)}">${esc(event.hash.slice(0, 16))}…</td>
        </tr>`;
      })
      .join("");
    if (state.tampered) {
      message.hidden = false;
      message.className = `result ${result.valid ? "" : "fail"}`;
      message.textContent = result.valid ? t("audit.verified") : t("audit.invalid", { seq: result.seq, detail: result.detail });
    } else {
      message.hidden = true;
    }
  }

  function applyTheme() {
    document.documentElement.dataset.theme = state.theme;
    el("theme-toggle").textContent = state.theme === "dark" ? t("theme.light") : t("theme.dark");
  }

  function applyStaticLabels() {
    document.documentElement.lang = state.locale;
    document.querySelectorAll("[data-i18n]").forEach((node) => {
      node.textContent = t(node.dataset.i18n);
    });
    document.querySelectorAll("[data-i18n-aria-label]").forEach((node) => {
      node.setAttribute("aria-label", t(node.dataset.i18nAriaLabel));
    });
    document.querySelectorAll("[data-locale]").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset.locale === state.locale));
    });
  }

  function runScenario() {
    const prompt = el("prompt").value.trim();
    if (!prompt) {
      el("prompt").focus();
      return;
    }
    const result = evaluate(prompt);
    state.lastResult = result;
    appendEvent(result, prompt);
    state.tampered = false;
    renderResult();
    renderChain(verifyChain());
  }

  function showChainMessage(ok, text) {
    const message = el("chain-message");
    message.hidden = false;
    message.className = `result ${ok ? "ok" : "fail"}`;
    message.textContent = text;
  }

  function bindEvents() {
    document.querySelectorAll("[data-locale]").forEach((button) => {
      button.addEventListener("click", () => {
        state.locale = button.dataset.locale;
        applyStaticLabels();
        applyTheme();
        renderScenarios();
        renderResult();
        renderChain(verifyChain());
      });
    });
    el("theme-toggle").addEventListener("click", () => {
      state.theme = state.theme === "dark" ? "light" : "dark";
      if (window.localStorage) window.localStorage.setItem("aih-demo-theme", state.theme);
      applyTheme();
    });
    el("run").addEventListener("click", runScenario);
    el("reset-prompt").addEventListener("click", () => {
      el("prompt").value = SCENARIOS[state.scenario].prompt;
      renderScenarios();
    });
    el("verify-chain").addEventListener("click", () => {
      const verification = verifyChain();
      renderChain(verification);
      showChainMessage(
        verification.valid,
        verification.valid
          ? t("audit.valid", { count: verification.count, head: verification.head.slice(0, 12) })
          : t("audit.invalid", { seq: verification.seq, detail: verification.detail })
      );
    });
    el("tamper-chain").addEventListener("click", () => {
      if (!state.events.length) return;
      const verification = tamperAndVerify();
      if (verification && verification.valid) showChainMessage(false, t("audit.tamperDone"));
    });
    el("reset-chain").addEventListener("click", () => {
      state.events = [];
      state.tampered = false;
      renderChain(verifyChain());
      showChainMessage(true, t("audit.resetDone"));
    });
  }

  function tamperAndVerify() {
    if (!state.events.length) return;
    state.events[0].payload.risk_level = "minimal_risk";
    state.events[0].payload.approval_required = false;
    state.tampered = true;
    const verification = verifyChain();
    renderChain(verification);
    showChainMessage(
      verification.valid,
      verification.valid
        ? t("audit.valid", { count: verification.count, head: verification.head.slice(0, 12) })
        : t("audit.invalid", { seq: verification.seq, detail: verification.detail })
    );
    return verification;
  }

  function init() {
    const params = new URLSearchParams(window.location.search);
    const storedLocale = window.localStorage ? window.localStorage.getItem("aih-demo-locale") : null;
    if (storedLocale && I18N[storedLocale]) state.locale = storedLocale;
    const queryLocale = params.get("lang");
    if (queryLocale && I18N[queryLocale]) state.locale = queryLocale;
    const storedTheme = window.localStorage ? window.localStorage.getItem("aih-demo-theme") : null;
    if (storedTheme === "light" || storedTheme === "dark") state.theme = storedTheme;
    else if (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) state.theme = "dark";
    const queryTheme = params.get("theme");
    if (queryTheme === "light" || queryTheme === "dark") state.theme = queryTheme;
    const queryScenario = params.get("scenario");
    applyTheme();
    applyStaticLabels();
    renderScenarios();
    bindEvents();
    if (queryScenario && SCENARIOS[queryScenario]) {
      state.scenario = queryScenario;
      renderScenarios();
    }
    el("prompt").value = SCENARIOS[state.scenario].prompt;
    runScenario();
    if (params.get("tamper") === "1") tamperAndVerify();
  }

  if (typeof window !== "undefined") {
    window.AIHPlayground = { sha256Hex, canonicalJson, classify, redactPii, restorePii, evaluate, appendEvent, verifyChain, state, I18N };
  }
  if (typeof document !== "undefined") {
    document.addEventListener("DOMContentLoaded", init);
  }
})();
