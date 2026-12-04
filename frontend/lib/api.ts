export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Severity = "critical" | "high" | "medium" | "low";
export type Turn = { speaker: "agent" | "customer"; text: string; start: number };
export type Flag = { rule_id: string; severity: Severity; evidence_quote: string; turn_index: number; confidence: number };
export type Action = { tool: string; args: Record<string, unknown>; reason: string; evidence_quote: string; turn_index: number };
export type Rejected = { action: Action; code: string; reason: string };
export type Entities = Record<string, string | number | null>;
export type CallState = {
  call_id: string; customer_id: string | null;
  transcript: { call_id: string; language: string; turns: Turn[] } | null;
  triage: { call_type: string; language: string; needs_compliance: boolean; needs_actions: boolean } | null;
  extraction: { intent: string; secondary_intent: string | null; entities: Entities } | null;
  compliance: Flag[];
  summary: { summary: string; sentiment_start: string; sentiment_end: string; resolution_status: string } | null;
  proposed_actions: Action[]; rejected_by_guardrails: Rejected[];
  approvals: { index: number; tool: string; decision: string; approval_id: number; decided_by: string; note: string }[];
  executed: { index: number; tool: string; approval_id: number; ok: boolean; error: { message: string } | null; dry_run: boolean }[];
  errors: string[]; dropped: unknown[];
};
export type RunStatus = "running" | "awaiting_approval" | "completed" | "failed";
export type Run = { run_id: string; call_id: string; status: RunStatus; error: string | null; result: CallState | null; created_at: string; pending_actions: Action[] };
export type CallRow = {
  call_id: string; language: string; turns: number; source: "sample" | "synthetic" | "upload";
  run: { run_id: string; status: RunStatus; intent: string | null; flags: number | null; sentiment_start: string | null; sentiment_end: string | null } | null;
};
export type TraceNode = {
  id: number; node: string; status: "running" | "ok" | "error"; prompt_version: string | null; model: string | null;
  tokens_in: number; tokens_out: number; cost_inr: number; llm_calls: number; started_at: string; finished_at: string | null;
  latency_ms: number | null; detail: Record<string, unknown> | null;
};
export type Trace = {
  nodes: TraceNode[]; totals: { cost_inr: number; tokens_in: number; tokens_out: number; llm_calls: number };
  write_calls: { tool: string; status: string; error_code: string | null; approved_by: string; at: string }[];
};
export type Decision = { index: number; decision: "approve" | "edit" | "reject"; args?: Record<string, unknown>; decided_by?: string };

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API}${path}`, { ...init, headers: { "Content-Type": "application/json" } });
  } catch {
    throw new ApiError(0, "Cannot reach the API. Is it running on " + API + "?");
  }
  if (!res.ok) {
    let detail = res.statusText;
    try { const j = await res.json(); detail = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch { /* keep statusText */ }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}
export const get = <T,>(path: string) => call<T>(path);
export const post = <T,>(path: string, body: unknown) => call<T>(path, { method: "POST", body: JSON.stringify(body) });

export const errMsg = (e: unknown) => (e instanceof Error ? e.message : String(e));
export const pretty = (s: string) => s.replace(/_/g, " ");
export const str = (v: unknown) => (typeof v === "string" ? v : JSON.stringify(v));
