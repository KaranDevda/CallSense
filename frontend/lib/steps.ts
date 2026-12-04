export const RULES: Record<string, string> = {
  R1: "Never ask for OTP / PIN / CVV / card number", R2: "Refund promise shorter than policy (5–7 working days)",
  R3: "Verify identity before sharing order details", R4: "Offer escalation when a supervisor is requested",
  R5: "No abusive or dismissive language", R6: "Give a ticket / reference number for complaints",
  R7: "Never share another customer's information", R8: "Close by asking if anything else is needed",
};

export const STEPS = [
  { key: "ingest", label: "Ingest + PII mask", sub: "code" },
  { key: "triage", label: "Triage", sub: "triage-v1" },
  { key: "extractor", label: "Extractor", sub: "extractor-v1" },
  { key: "compliance", label: "Compliance", sub: "compliance-v1" },
  { key: "summary", label: "Summary", sub: "summary-v1" },
  { key: "planner", label: "Action planner", sub: "reads MCP tools" },
  { key: "guardrails", label: "Guardrails", sub: "code, not a model" },
  { key: "approval", label: "Human approval", sub: "graph pauses" },
  { key: "execute", label: "Execute via MCP", sub: "approved writes only" },
  { key: "store", label: "Trace + store", sub: "traces table" },
] as const;
export type StepKey = (typeof STEPS)[number]["key"];
export type StepState = "pending" | "running" | "done" | "paused" | "skipped" | "failed";

export const WRITE_TOOLS = new Set(["create_task", "schedule_callback", "draft_email", "flag_call_for_review", "update_ticket_status"]);

// trace node name (backend) -> step key (UI)
export const NODE_TO_STEP: Record<string, StepKey> = { await_approval: "approval" };
