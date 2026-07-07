// Typen en fetch-helpers voor de FastAPI-backend (via Vite-proxy op /api).

export interface Position {
  symbol: string;
  name: string;
  sector: string;
  quantity: number;
  avg_cost: number;
  last_price: number | null;
  market_value: number;
  weight_pct: number;
  unrealized_pnl: number;
}

export interface Portfolio {
  cash: number;
  currency: string;
  total_value: number;
  positions: Position[];
  sector_weights: Record<string, number>;
}

export interface WatchlistItem {
  symbol: string;
  name: string;
  sector: string;
  region: string;
  currency: string;
  last_price: number | null;
}

export type ProposalStatus =
  | "pending_risk"
  | "rejected_risk"
  | "pending_approval"
  | "approved"
  | "rejected"
  | "executed"
  | "failed"
  | "noop";

export interface Proposal {
  id: number;
  symbol: string;
  action: string;
  quantity: number;
  time_horizon: string | null;
  rationale: string | null;
  confidence: number | null;
  status: ProposalStatus;
  risk_notes: string | null;
  reference_price: number | null;
  model: string | null;
  created_at: string | null;
  decided_at: string | null;
  executed_at: string | null;
}

export interface OrderInfo {
  id: number;
  status: string;
  fill_price: number | null;
  broker_backend: string;
  trading_mode: string;
  detail: string | null;
  created_at: string;
}

export interface ProposalDetail extends Proposal {
  analysis_context: Record<string, unknown> | null;
  orders: OrderInfo[];
}

export interface ApproveResult {
  proposal: Proposal;
  order_status: string;
  fill_price: number | null;
  detail: string | null;
}

export interface AdminStatus {
  trading_mode: string;
  trading_mode_error: string | null;
  broker_backend: string;
  anthropic_model: string;
  anthropic_key_configured: boolean;
  risk_limits: Record<string, unknown>;
}

export interface AuditEvent {
  id: number;
  ts: string;
  event_type: string;
  actor: string;
  entity_type: string | null;
  entity_id: string | null;
  message: string;
  payload: Record<string, unknown> | null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body && body.detail) {
        detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // geen JSON-body; houd de statuscode aan
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

function post<T>(path: string, body?: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export const api = {
  portfolio: () => request<Portfolio>("/api/portfolio"),
  watchlist: () => request<WatchlistItem[]>("/api/portfolio/watchlist"),
  proposals: (status?: ProposalStatus) =>
    request<Proposal[]>(`/api/proposals${status ? `?status=${encodeURIComponent(status)}` : ""}`),
  proposal: (id: number) => request<ProposalDetail>(`/api/proposals/${id}`),
  approve: (id: number) => post<ApproveResult>(`/api/proposals/${id}/approve`),
  reject: (id: number) => post<Proposal>(`/api/proposals/${id}/reject`),
  runPipeline: () => post<Record<string, unknown>>("/api/admin/pipeline/run"),
  runAnalysis: () => post<Record<string, unknown>>("/api/admin/analysis/run"),
  adminStatus: () => request<AdminStatus>("/api/admin/status"),
  audit: (params: { event_type?: string; actor?: string; q?: string; limit?: number }) => {
    const qs = new URLSearchParams();
    if (params.event_type) qs.set("event_type", params.event_type);
    if (params.actor) qs.set("actor", params.actor);
    if (params.q) qs.set("q", params.q);
    if (params.limit) qs.set("limit", String(params.limit));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<AuditEvent[]>(`/api/audit${suffix}`);
  },
};

// --- Weergavehulpen -------------------------------------------------------

export function fmtMoney(value: number | null | undefined, currency = "EUR"): string {
  if (value === null || value === undefined) return "—";
  try {
    return new Intl.NumberFormat("nl-NL", { style: "currency", currency }).format(value);
  } catch {
    return `${value.toFixed(2)} ${currency}`;
  }
}

export function fmtNumber(value: number | null | undefined, decimals = 2): string {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat("nl-NL", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("nl-NL", { dateStyle: "short", timeStyle: "medium" }).format(d);
}

export function fmtConfidence(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const pct = value <= 1 ? value * 100 : value;
  return `${Math.round(pct)}%`;
}

export function actionLabel(action: string): string {
  const a = action.toLowerCase();
  if (a === "buy" || a === "kopen") return "Kopen";
  if (a === "sell" || a === "verkopen") return "Verkopen";
  return action;
}

export const statusLabels: Record<ProposalStatus, string> = {
  pending_risk: "Wacht op risicocheck",
  rejected_risk: "Afgewezen door risicocheck",
  pending_approval: "Wacht op goedkeuring",
  approved: "Goedgekeurd",
  rejected: "Afgewezen",
  executed: "Uitgevoerd",
  failed: "Mislukt",
  noop: "Geen actie",
};
