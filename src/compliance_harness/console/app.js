"use strict";

const I18N = {
  de: {
    "app.title": "Compliance-Konsole",
    "app.subtitle": "Laufzeitnachweise für KI-Verordnung (EU) 2024/1689 und DSGVO",
    "controls.language": "Sprache",
    "controls.tabs": "Bereiche",
    "nav.overview": "Übersicht",
    "nav.purposes": "Verwendungszwecke",
    "nav.approvals": "Freigaben",
    "nav.reports": "Audit & Berichte",
    "actions.refresh": "Aktualisieren",
    "theme.toDark": "Dunkel",
    "theme.toLight": "Hell",
    "overview.serviceTitle": "Dienst & Richtlinie",
    "overview.auditTitle": "Audit-Kette",
    "overview.adaptersTitle": "Adapter",
    "facts.service": "Dienst",
    "facts.version": "Version",
    "facts.policyHash": "Richtlinien-Hash (SHA-256)",
    "facts.locales": "Sprachen",
    "facts.auditMode": "Signaturmodus",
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
    "approvals.title": "Menschliche Freigaben",
    "approvals.description": "Offene und entschiedene Freigabe-Tickets nach Art. 14 der KI-Verordnung.",
    "approvals.filter": "Filter",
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
    "risk.prohibited": "Verboten",
    "risk.high_risk": "Hochrisiko",
    "risk.limited_risk": "Begrenztes Risiko",
    "risk.minimal_risk": "Minimales Risiko",
    "reports.verifyTitle": "Audit-Kette prüfen",
    "reports.verifyHint": "Berechnet die vollständige SHA-256-Hash-Kette neu.",
    "reports.verify": "Kette prüfen",
    "reports.verifyOk": "Gültig · {events} Ereignisse · Kopf {head}",
    "reports.verifyFail": "Ungültig bei Sequenz {seq}: {detail}",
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
    "footer.note": "Technische Durchsetzungs- und Nachweisschicht. Keine Rechtsberatung und keine Zertifizierung.",
    "error.loadFailed": "Daten konnten nicht geladen werden: {detail}",
    "error.actionFailed": "Aktion fehlgeschlagen: {detail}",
    "toast.decided": "Ticket {ticket} wurde aktualisiert."
  },
  en: {
    "app.title": "Compliance Console",
    "app.subtitle": "Runtime evidence for the EU AI Act (2024/1689) and GDPR",
    "controls.language": "Language",
    "controls.tabs": "Sections",
    "nav.overview": "Overview",
    "nav.purposes": "Purposes",
    "nav.approvals": "Approvals",
    "nav.reports": "Audit & Reports",
    "actions.refresh": "Refresh",
    "theme.toDark": "Dark",
    "theme.toLight": "Light",
    "overview.serviceTitle": "Service & policy",
    "overview.auditTitle": "Audit chain",
    "overview.adaptersTitle": "Adapters",
    "facts.service": "Service",
    "facts.version": "Version",
    "facts.policyHash": "Policy hash (SHA-256)",
    "facts.locales": "Locales",
    "facts.auditMode": "Signature mode",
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
    "approvals.title": "Human approvals",
    "approvals.description": "Pending and decided approval tickets under Art. 14 of the AI Act.",
    "approvals.filter": "Filter",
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
    "risk.prohibited": "Prohibited",
    "risk.high_risk": "High risk",
    "risk.limited_risk": "Limited risk",
    "risk.minimal_risk": "Minimal risk",
    "reports.verifyTitle": "Verify audit chain",
    "reports.verifyHint": "Recomputes the full SHA-256 hash chain.",
    "reports.verify": "Verify chain",
    "reports.verifyOk": "Valid · {events} events · head {head}",
    "reports.verifyFail": "Invalid at sequence {seq}: {detail}",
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
    "footer.note": "Technical runtime enforcement and evidence layer. Not legal advice or regulatory certification.",
    "error.loadFailed": "Could not load data: {detail}",
    "error.actionFailed": "Action failed: {detail}",
    "toast.decided": "Ticket {ticket} was updated."
  },
  fr: {
    "app.title": "Console de conformité",
    "app.subtitle": "Preuves d'exécution pour le règlement sur l'IA (UE) 2024/1689 et le RGPD",
    "controls.language": "Langue",
    "controls.tabs": "Sections",
    "nav.overview": "Vue d'ensemble",
    "nav.purposes": "Finalités",
    "nav.approvals": "Validations",
    "nav.reports": "Audit et rapports",
    "actions.refresh": "Actualiser",
    "theme.toDark": "Sombre",
    "theme.toLight": "Clair",
    "overview.serviceTitle": "Service et politique",
    "overview.auditTitle": "Chaîne d'audit",
    "overview.adaptersTitle": "Adaptateurs",
    "facts.service": "Service",
    "facts.version": "Version",
    "facts.policyHash": "Empreinte de la politique (SHA-256)",
    "facts.locales": "Langues",
    "facts.auditMode": "Mode de signature",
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
    "approvals.title": "Validations humaines",
    "approvals.description": "Tickets de validation en attente et décidés au titre de l'art. 14 du règlement sur l'IA.",
    "approvals.filter": "Filtre",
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
    "risk.prohibited": "Interdit",
    "risk.high_risk": "Risque élevé",
    "risk.limited_risk": "Risque limité",
    "risk.minimal_risk": "Risque minimal",
    "reports.verifyTitle": "Vérifier la chaîne d'audit",
    "reports.verifyHint": "Recalcule la chaîne de hachage SHA-256 complète.",
    "reports.verify": "Vérifier la chaîne",
    "reports.verifyOk": "Valide · {events} événements · tête {head}",
    "reports.verifyFail": "Invalide à la séquence {seq} : {detail}",
    "reports.inventoryTitle": "Inventaire du système d'IA",
    "reports.inventoryHint": "Synthèse annexe IV : politique, adaptateurs, finalités, audit, validations.",
    "reports.inventoryJson": "JSON",
    "reports.inventoryMd": "Markdown",
    "reports.exportTitle": "Export de l'audit",
    "reports.exportHint": "Extrait haché de la chaîne d'audit avec statut de vérification.",
    "reports.auditExportJson": "JSON",
    "reports.auditExportMd": "Markdown",
    "reports.cbomTitle": "Inventaire cryptographique (CBOM)",
    "reports.cbomHint": "CBOM CycloneDX généré par pqc-cbom-scan.",
    "reports.cbom": "CBOM JSON",
    "footer.note": "Couche technique d'application et de preuve. Pas un conseil juridique ni une certification.",
    "error.loadFailed": "Impossible de charger les données : {detail}",
    "error.actionFailed": "Échec de l'action : {detail}",
    "toast.decided": "Le ticket {ticket} a été mis à jour."
  }
};

const state = {
  locale: localStorage.getItem("aih-locale") || "de",
  theme: localStorage.getItem("aih-theme") || "light",
  tab: "overview",
  approvalFilter: "pending"
};

if (!I18N[state.locale]) state.locale = "de";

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

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      accept: "application/json",
      "accept-language": state.locale,
      ...(options.body ? { "content-type": "application/json" } : {}),
      ...(options.headers || {})
    }
  });
  let body = {};
  try {
    body = await response.json();
  } catch (_) {
    body = {};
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
      [t("facts.locales"), esc(health.supported_locales.join(", "))],
      [t("facts.auditMode"), esc(health.audit_mode)]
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
  } catch (error) {
    body.innerHTML = "";
    empty.hidden = false;
    empty.textContent = t("error.loadFailed", { detail: error.message });
  }
}

function ticketHtml(ticket) {
  const pending = ticket.status === "pending";
  const details = ticket.details && Object.keys(ticket.details).length
    ? `<details><summary class="muted">${esc(t("approvals.details"))}</summary><pre class="details">${esc(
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
      <dl class="ticket-facts">
        <dt>${esc(t("approvals.source"))}</dt><dd>${esc(ticket.source)}${ticket.agent_role ? ` · ${esc(ticket.agent_role)}` : ""}</dd>
        <dt>${esc(t("approvals.created"))}</dt><dd class="mono">${esc(ticket.created_at)}</dd>
        ${ticket.purpose_id ? `<dt>${esc(t("nav.purposes"))}</dt><dd class="mono">${esc(ticket.purpose_id)}</dd>` : ""}
        ${ticket.reason ? `<dt>${esc(t("approvals.rationale"))}</dt><dd>${esc(ticket.reason)}</dd>` : ""}
        ${decisionRows}
      </dl>
      ${details}
      ${form}
    </article>`;
}

async function loadApprovals() {
  const list = el("approval-list");
  const empty = el("approval-empty");
  const filter = state.approvalFilter;
  const query = filter ? `?status=${encodeURIComponent(filter)}&limit=100` : "?limit=100";
  try {
    const data = await api(`/api/v1/approvals${query}`);
    list.innerHTML = data.tickets.map(ticketHtml).join("");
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
  if (tab === "approvals") loadApprovals();
}

function bindEvents() {
  document.querySelectorAll("[data-locale]").forEach((button) => {
    button.addEventListener("click", () => {
      state.locale = button.dataset.locale;
      localStorage.setItem("aih-locale", state.locale);
      applyStaticLabels();
      applyTheme();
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

  el("approval-filter").addEventListener("change", (event) => {
    state.approvalFilter = event.target.value;
    loadApprovals();
  });

  document.querySelectorAll(".tab").forEach((button) => {
    button.addEventListener("click", () => showTab(button.dataset.tab));
  });

  el("approval-list").addEventListener("click", (event) => {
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
}

function init() {
  applyTheme();
  applyStaticLabels();
  el("approval-filter").value = state.approvalFilter;
  bindEvents();
  showTab(state.tab);
}

document.addEventListener("DOMContentLoaded", init);
