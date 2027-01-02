/**
 * Minimal, dependency-free TypeScript client for the Enterprise AI Compliance Harness.
 * Requires a runtime with global fetch (Node.js 18+, modern browsers, Bun, Deno).
 */

export type RiskLevel = "prohibited" | "high_risk" | "limited_risk" | "minimal_risk";

export interface ChatMessage {
  role: "system" | "user" | "assistant";
  content: string;
}

export interface ChatCompliance {
  risk_level: RiskLevel;
  category: string;
  blocked?: boolean;
  disclosure?: string | null;
  approval_id?: string | null;
  audit_hash?: string | null;
  [key: string]: unknown;
}

export interface ChatCompletionResponse {
  id: string;
  model: string;
  choices: Array<{ index: number; message: ChatMessage; finish_reason?: string | null }>;
  compliance: ChatCompliance;
}

export interface ChatRequestOptions {
  model?: string;
  messages: ChatMessage[];
  purpose_id?: string;
  locale?: string;
}

export interface SimulateRequest {
  prompt?: string;
  tool?: string;
  purpose_id?: string;
  risk_tier?: RiskLevel;
  require_approval?: boolean;
  record_audit?: boolean;
  locale?: string;
}

export interface SimulateResponse {
  risk_level: RiskLevel;
  category: string;
  rule_ids: string[];
  legal_references: string[];
  blocked: boolean;
  approval_required: boolean;
  pii_redaction_count: number;
  policy_version: string;
  recorded: boolean;
  audit_seq?: number | null;
  [key: string]: unknown;
}

export interface ApprovalCounts {
  pending: number;
  approved: number;
  rejected: number;
}

export interface ApprovalTicket {
  id: string;
  tenant_id: string;
  source: string;
  status: "pending" | "approved" | "rejected";
  action: string;
  risk_level: RiskLevel;
  reason?: string;
  purpose_id?: string | null;
  reviewer_id?: string | null;
  rationale?: string | null;
  created_at: string;
  decided_at?: string | null;
  [key: string]: unknown;
}

export interface ApprovalListResponse {
  tickets: ApprovalTicket[];
  total: number;
  limit: number;
  offset: number;
  counts: ApprovalCounts;
}

export interface ApprovalDecisionPayload {
  reviewer_id: string;
  rationale?: string;
}

export interface AuditVerificationResponse {
  valid: boolean;
  event_count: number;
  head_hash: string;
  signature_mode: string;
  broken_at_seq: number | null;
  detail?: string | null;
}

export class ComplianceApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly compliance: Record<string, unknown>;

  constructor(status: number, code: string, message: string, compliance: Record<string, unknown> = {}) {
    super(message);
    this.name = "ComplianceApiError";
    this.status = status;
    this.code = code;
    this.compliance = compliance;
  }
}

export interface ComplianceClientOptions {
  baseUrl: string;
  apiKey?: string;
  defaultLocale?: string;
  fetchImpl?: typeof fetch;
}

export class ComplianceClient {
  private readonly baseUrl: string;
  private readonly apiKey?: string;
  private readonly defaultLocale: string;
  private readonly fetchImpl: typeof fetch;

  constructor(options: ComplianceClientOptions) {
    this.baseUrl = options.baseUrl.replace(/\/+$/, "");
    this.apiKey = options.apiKey;
    this.defaultLocale = options.defaultLocale ?? "en";
    this.fetchImpl = options.fetchImpl ?? fetch;
  }

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      accept: "application/json",
      "accept-language": this.defaultLocale,
      ...(init.body ? { "content-type": "application/json" } : {}),
      ...(this.apiKey ? { "x-api-key": this.apiKey } : {}),
      ...((init.headers as Record<string, string> | undefined) ?? {})
    };
    const response = await this.fetchImpl(`${this.baseUrl}${path}`, { ...init, headers });
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    if (!response.ok) {
      const record = (body ?? {}) as Record<string, unknown>;
      const error = (record.error ?? {}) as Record<string, unknown>;
      throw new ComplianceApiError(
        response.status,
        typeof error.code === "string" ? error.code : "error",
        typeof error.message === "string" ? error.message : `HTTP ${response.status}`,
        (error.compliance as Record<string, unknown> | undefined) ?? {}
      );
    }
    return body as T;
  }

  /** OpenAI-compatible chat completion routed through the compliance pipeline. */
  chat(options: ChatRequestOptions): Promise<ChatCompletionResponse> {
    const payload = {
      model: options.model ?? "gpt-4o-mini",
      messages: options.messages,
      metadata: {
        locale: options.locale ?? this.defaultLocale,
        ...(options.purpose_id ? { purpose_id: options.purpose_id } : {})
      }
    };
    return this.request<ChatCompletionResponse>("/api/v1/chat/completions", {
      method: "POST",
      body: JSON.stringify(payload)
    });
  }

  /** Dry-run classification, PII preview and Art. 14 / Art. 50 decisions without a model call. */
  simulate(options: SimulateRequest): Promise<SimulateResponse> {
    return this.request<SimulateResponse>("/api/v1/policy/simulate", {
      method: "POST",
      body: JSON.stringify({ locale: this.defaultLocale, ...options })
    });
  }

  /** Tenant-scoped human approval queue with optional filters. */
  listApprovals(filters: { status?: string; risk_level?: RiskLevel; limit?: number; offset?: number } = {}): Promise<ApprovalListResponse> {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(filters)) {
      if (value !== undefined && value !== "") params.set(key, String(value));
    }
    const query = params.toString();
    return this.request<ApprovalListResponse>(`/api/v1/approvals${query ? `?${query}` : ""}`);
  }

  /** Approve or reject a pending approval ticket. */
  decideApproval(ticketId: string, decision: "approve" | "reject", payload: ApprovalDecisionPayload): Promise<ApprovalTicket> {
    return this.request<ApprovalTicket>(`/api/v1/approvals/${encodeURIComponent(ticketId)}/${decision}`, {
      method: "POST",
      body: JSON.stringify(payload)
    });
  }

  /** Recompute and verify the SHA-256 audit hash chain. */
  verifyAudit(): Promise<AuditVerificationResponse> {
    return this.request<AuditVerificationResponse>("/api/v1/audit/verify");
  }
}
