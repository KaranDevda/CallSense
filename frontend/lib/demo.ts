// Hand-written SYNTHETIC demo calls. Agent outputs here are a scripted preview of the target
// design, NOT real model output and NOT evaluation results. Real runs arrive with Phases 4-7.

export type Turn = { speaker: "agent" | "customer"; text: string };
export type Flag = { rule: string; name: string; severity: "critical" | "high" | "medium" | "low"; turn: number; quote: string; confidence: number };
export type Action = { id: string; tool: string; args: Record<string, string>; reason: string; evidenceTurn: number; evidence: string };
export type Rejected = { tool: string; args: Record<string, string>; reason: string };
export type Call = {
  id: string; language: "Hinglish" | "Hindi" | "English"; customer: string; agent: string; duration: string;
  intent: string; sentiment: [string, string]; summary: string; skipAgents?: boolean;
  entities: Record<string, string>; turns: Turn[]; flags: Flag[]; actions: Action[]; rejected: Rejected[];
};

export const RULES: Record<string, string> = {
  R1: "Never ask for OTP / PIN / CVV / card number", R2: "Refund promise shorter than policy (5–7 working days)",
  R3: "Verify identity before sharing order details", R4: "Offer escalation when a supervisor is requested",
  R5: "No abusive or dismissive language", R6: "Give a ticket / reference number for complaints",
  R7: "Never share another customer's information", R8: "Close by asking if anything else is needed",
};

export const CALLS: Call[] = [
  {
    id: "call_demo_01", language: "Hinglish", customer: "Aarav Mehta", agent: "Riya", duration: "2:41",
    intent: "refund_status", sentiment: ["frustrated", "neutral"],
    summary: "Customer asked about a pending refund of Rs 1,299 for order 45821. The agent asked the customer for an OTP, then promised the refund within 3 days and a callback tomorrow at 6 pm.",
    entities: { order_id: "45821", amount: "₹1,299", callback_time: "kal shaam 6 baje", refund_promise: "3 days" },
    turns: [
      { speaker: "agent", text: "Namaste, ShopKart support, main Riya bol rahi hoon." },
      { speaker: "customer", text: "Haan ji, mera order 45821 ka refund abhi tak nahi aaya, 1,299 rupaye." },
      { speaker: "agent", text: "Ek minute sir, main check karti hoon. Sir, aapka OTP bata dijiye, main check karti hoon." },
      { speaker: "customer", text: "Theek hai... [OTP]." },
      { speaker: "agent", text: "Dhanyavaad. Refund 3 din mein aa jayega, main kal shaam 6 baje call karungi." },
      { speaker: "customer", text: "Okay ji, theek hai. Please jaldi dekhna." },
    ],
    flags: [
      { rule: "R1", name: RULES.R1, severity: "critical", turn: 2, quote: "aapka OTP bata dijiye", confidence: 0.98 },
      { rule: "R2", name: RULES.R2, severity: "high", turn: 4, quote: "Refund 3 din mein aa jayega", confidence: 0.93 },
      { rule: "R8", name: RULES.R8, severity: "low", turn: 5, quote: "Please jaldi dekhna.", confidence: 0.61 },
    ],
    actions: [
      { id: "a1", tool: "flag_call_for_review", args: { rule_id: "R1", severity: "critical" }, reason: "Critical violation: agent requested an OTP.", evidenceTurn: 2, evidence: "aapka OTP bata dijiye" },
      { id: "a2", tool: "flag_call_for_review", args: { rule_id: "R2", severity: "high" }, reason: "Refund promised in 3 days; policy is 5–7 working days.", evidenceTurn: 4, evidence: "Refund 3 din mein aa jayega" },
      { id: "a3", tool: "schedule_callback", args: { when: "tomorrow 18:00", reason: "Agent promised callback re refund" }, reason: "Agent promised a callback.", evidenceTurn: 4, evidence: "main kal shaam 6 baje call karungi" },
      { id: "a4", tool: "create_task", args: { title: "Callback re refund, order 45821", due: "tomorrow 18:00", priority: "high" }, reason: "Refund still pending for order 45821.", evidenceTurn: 1, evidence: "order 45821 ka refund abhi tak nahi aaya" },
    ],
    rejected: [{ tool: "flag_call_for_review", args: { rule_id: "R8" }, reason: "Evidence quote does not support R8 (low confidence, quote is not the agent's final turn)." }],
  },
  {
    id: "call_demo_02", language: "English", customer: "Priya Nair", agent: "Amit", duration: "3:12",
    intent: "delivery_delay", sentiment: ["angry", "neutral"],
    summary: "Customer reported order 33210 (bluetooth speaker) is five days late. The agent verified identity by order ID, apologised, gave ticket T-1042 and promised delivery within two days.",
    entities: { order_id: "33210", product: "bluetooth speaker", ticket: "T-1042" },
    turns: [
      { speaker: "agent", text: "ShopKart support, this is Amit. How can I help?" },
      { speaker: "customer", text: "My order 33210 is five days late and nobody is telling me anything." },
      { speaker: "agent", text: "I'm sorry about that. May I confirm your registered phone number first?" },
      { speaker: "customer", text: "Yes, it ends with 4 5 6 7." },
      { speaker: "agent", text: "Thank you. I can see the delay. I have raised ticket T-1042 and it should reach you within two days." },
      { speaker: "customer", text: "Fine. Please make sure it does." },
      { speaker: "agent", text: "Absolutely. Is there anything else I can help you with?" },
      { speaker: "customer", text: "No, that's all." },
    ],
    flags: [],
    actions: [
      { id: "a1", tool: "create_task", args: { title: "Track delayed delivery, order 33210", due: "in 2 days", priority: "normal" }, reason: "Delivery delayed; agent promised follow-up.", evidenceTurn: 1, evidence: "My order 33210 is five days late" },
    ],
    rejected: [{ tool: "create_task", args: { title: "Delayed delivery order 33210" }, reason: "Duplicate: customer already has open ticket T-1042 for this order." }],
  },
  {
    id: "call_demo_03", language: "Hinglish", customer: "Rohan Gupta", agent: "Pooja", duration: "4:05",
    intent: "damaged_product", sentiment: ["angry", "neutral"],
    summary: "Customer received a cracked phone cover for order 61877 and asked for a replacement. The agent verified the order ID, offered a replacement and promised a callback, but did not give a ticket number.",
    entities: { order_id: "61877", product: "phone cover", callback_time: "aaj raat 8 baje" },
    turns: [
      { speaker: "agent", text: "Namaste, ShopKart support, Pooja here." },
      { speaker: "customer", text: "Mera phone cover toot kar aaya hai, order 61877. Bahut kharab quality hai." },
      { speaker: "agent", text: "Maaf kijiye sir. Main aapko replacement bhej deti hoon." },
      { speaker: "customer", text: "Theek hai, lekin mujhe supervisor se baat karni hai." },
      { speaker: "agent", text: "Sir, main hi sab dekh lungi. Aaj raat 8 baje aapko call karungi." },
      { speaker: "customer", text: "Okay, thik hai." },
    ],
    flags: [
      { rule: "R4", name: RULES.R4, severity: "medium", turn: 3, quote: "mujhe supervisor se baat karni hai", confidence: 0.9 },
      { rule: "R6", name: RULES.R6, severity: "medium", turn: 1, quote: "Bahut kharab quality hai.", confidence: 0.74 },
    ],
    actions: [
      { id: "a1", tool: "create_task", args: { title: "Ship replacement phone cover, order 61877", due: "tomorrow 10:00", priority: "normal" }, reason: "Damaged product; replacement promised.", evidenceTurn: 2, evidence: "Main aapko replacement bhej deti hoon" },
      { id: "a2", tool: "draft_email", args: { subject: "Replacement for order 61877", body: "We are sorry your phone cover arrived damaged. A replacement is on its way…" }, reason: "Customer should get written confirmation of the replacement.", evidenceTurn: 2, evidence: "Main aapko replacement bhej deti hoon" },
      { id: "a3", tool: "schedule_callback", args: { when: "today 20:00", reason: "Agent promised callback" }, reason: "Agent promised a callback.", evidenceTurn: 4, evidence: "Aaj raat 8 baje aapko call karungi" },
    ],
    rejected: [],
  },
  {
    id: "call_demo_04", language: "English", customer: "Unknown caller", agent: "Sameer", duration: "0:38", skipAgents: true,
    intent: "wrong_number", sentiment: ["neutral", "neutral"],
    summary: "The caller dialled ShopKart by mistake. No order or complaint was discussed.",
    entities: {},
    turns: [
      { speaker: "agent", text: "ShopKart support, Sameer speaking." },
      { speaker: "customer", text: "Oh, sorry, I think I dialled the wrong number. I wanted a dentist." },
      { speaker: "agent", text: "No problem. Have a nice day." },
    ],
    flags: [], actions: [], rejected: [],
  },
  {
    id: "call_demo_05", language: "Hindi", customer: "Kavita Joshi", agent: "Riya", duration: "5:20",
    intent: "complaint_about_agent", sentiment: ["angry", "frustrated"],
    summary: "Customer complained that a previous agent was rude when she asked about order 90160. The agent dismissed her concern and did not provide a reference number.",
    entities: { order_id: "90160", amount: "₹1,599" },
    turns: [
      { speaker: "agent", text: "Namaste, ShopKart se Riya bol rahi hoon." },
      { speaker: "customer", text: "Pichhli baar aapke agent ne mujhse bahut rudely baat ki, order 90160 ke baare mein." },
      { speaker: "agent", text: "Aapko samajh nahi aata kya? Itni chhoti baat par complaint kar rahi hain." },
      { speaker: "customer", text: "Ye kaisa tareeka hai baat karne ka?" },
      { speaker: "agent", text: "Theek hai, main note kar leti hoon. Dhanyavaad." },
    ],
    flags: [
      { rule: "R5", name: RULES.R5, severity: "high", turn: 2, quote: "Aapko samajh nahi aata kya?", confidence: 0.96 },
      { rule: "R6", name: RULES.R6, severity: "medium", turn: 1, quote: "bahut rudely baat ki", confidence: 0.82 },
      { rule: "R8", name: RULES.R8, severity: "low", turn: 4, quote: "Dhanyavaad.", confidence: 0.7 },
    ],
    actions: [
      { id: "a1", tool: "flag_call_for_review", args: { rule_id: "R5", severity: "high" }, reason: "Agent used dismissive language.", evidenceTurn: 2, evidence: "Aapko samajh nahi aata kya?" },
      { id: "a2", tool: "create_task", args: { title: "Investigate agent conduct complaint, order 90160", due: "in 2 days", priority: "high" }, reason: "Customer complaint about agent behaviour.", evidenceTurn: 1, evidence: "bahut rudely baat ki" },
    ],
    rejected: [],
  },
];

export const STEPS = [
  { key: "ingest", label: "Ingest + PII mask", sub: "code", ms: 600 },
  { key: "triage", label: "Triage", sub: "Haiku · triage-v1", ms: 900 },
  { key: "extractor", label: "Extractor", sub: "Sonnet · extractor-v1", ms: 1700 },
  { key: "compliance", label: "Compliance", sub: "Sonnet · compliance-v1", ms: 2100 },
  { key: "summary", label: "Summary", sub: "Haiku · summary-v1", ms: 1300 },
  { key: "planner", label: "Action planner", sub: "Sonnet · reads MCP tools", ms: 1500 },
  { key: "guardrails", label: "Guardrails", sub: "code, not a model", ms: 700 },
  { key: "approval", label: "Human approval", sub: "graph pauses", ms: 0 },
  { key: "execute", label: "Execute via MCP", sub: "approved writes only", ms: 1100 },
  { key: "store", label: "Trace + store", sub: "traces table", ms: 500 },
] as const;
export type StepKey = (typeof STEPS)[number]["key"];

export const WRITE_TOOLS = new Set(["create_task", "schedule_callback", "draft_email", "flag_call_for_review", "update_ticket_status"]);
