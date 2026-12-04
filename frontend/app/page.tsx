"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { CheckCircle2, ChevronRight, ClipboardList, Flag, Phone, Search, Upload } from "lucide-react";
import { Avatar, Chip, SEV, type Tone } from "@/components/ui";
import { API, errMsg, get, post, pretty, type CallRow, type RunStatus } from "@/lib/api";

const STATUS: Record<string, [string, Tone]> = {
  none: ["Not processed", "neutral"], running: ["Agents running", "brand"], awaiting_approval: ["Awaiting approval", "warn"],
  completed: ["Completed", "ok"], failed: ["Run failed", "crit"],
};
const FILTERS = ["All", "Needs review", "Completed"] as const;

function parseTranscript(text: string) {
  return text.split("\n").map((l) => l.trim()).filter(Boolean).map((l, i) => {
    const m = l.match(/^(agent|customer)\s*:\s*(.+)$/i);
    if (!m) throw new Error(`Line ${i + 1} must look like "agent: ..." or "customer: ..."`);
    return { speaker: m[1].toLowerCase(), text: m[2], start: i * 6 };
  });
}

function Paste({ onDone }: { onDone: (runId: string, callId: string) => void }) {
  const [text, setText] = useState("");
  const [lang, setLang] = useState("english");
  const [cust, setCust] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const go = async () => {
    setErr(null); setBusy(true);
    try {
      const turns = parseTranscript(text);
      const r = await post<{ run_id: string; call_id: string }>("/runs", { transcript: { call_id: "upload", language: lang, turns }, customer_id: cust || null });
      onDone(r.run_id, r.call_id);
    } catch (e) { setErr(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <div className="card space-y-3 p-4">
      <div className="text-[13px] font-semibold">Paste a synthetic transcript</div>
      <textarea value={text} onChange={(e) => setText(e.target.value)} rows={6} placeholder={"agent: Namaste, ShopKart support.\ncustomer: Mera refund nahi aaya.\n..."}
        className="w-full rounded-lg border border-line bg-surface p-3 font-mono text-[12.5px] outline-none focus:border-brand focus:ring-2 focus:ring-brand/15" />
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <select value={lang} onChange={(e) => setLang(e.target.value)} className="rounded-lg border border-line bg-surface px-2 py-1.5"><option>english</option><option>hinglish</option><option>hindi</option></select>
        <input value={cust} onChange={(e) => setCust(e.target.value)} placeholder="customer id (e.g. C0001, optional)" className="w-60 rounded-lg border border-line bg-surface px-3 py-1.5 text-[13px] outline-none focus:border-brand" />
        <button disabled={busy || !text.trim()} onClick={go} className="ml-auto rounded-xl bg-brand px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50">{busy ? "Starting…" : "Run agents"}</button>
      </div>
      {err && <p className="text-sm text-crit">{err}</p>}
      <p className="text-xs text-mute">Synthetic text only. Phone numbers, card numbers and OTP digits are masked before any model sees them.</p>
    </div>
  );
}

export default function Calls() {
  const router = useRouter();
  const [calls, setCalls] = useState<CallRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [f, setF] = useState<(typeof FILTERS)[number]>("All");
  const [pub, setPub] = useState(false);
  const [paste, setPaste] = useState(false);

  const load = useCallback(() => get<CallRow[]>("/calls").then((c) => { setCalls(c); setError(null); }).catch((e) => setError(errMsg(e))), []);
  useEffect(() => {
    load();
    fetch(`${API}/health`).then((r) => r.json()).then((j) => setPub(!!j.public_demo)).catch(() => {});
    const id = setInterval(load, 5000);
    return () => clearInterval(id);
  }, [load]);

  const st = (c: CallRow): RunStatus | "none" => c.run?.status ?? "none";
  const rows = (calls ?? []).filter((c) => (c.call_id + (c.run?.intent ?? "")).toLowerCase().includes(q.toLowerCase()))
    .filter((c) => f === "All" || (f === "Needs review" ? st(c) === "awaiting_approval" : st(c) === "completed"));
  const stats = [
    { label: "Calls in workspace", value: calls?.length ?? 0, icon: Phone, tone: "bg-indigo-50 text-indigo-600" },
    { label: "Awaiting approval", value: (calls ?? []).filter((c) => st(c) === "awaiting_approval").length, icon: ClipboardList, tone: "bg-amber-50 text-amber-600" },
    { label: "Compliance flags raised", value: (calls ?? []).reduce((n, c) => n + (c.run?.flags ?? 0), 0), icon: Flag, tone: "bg-red-50 text-red-600" },
    { label: "Runs completed", value: (calls ?? []).filter((c) => st(c) === "completed").length, icon: CheckCircle2, tone: "bg-green-50 text-green-600" },
  ];
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><h1 className="text-[22px] font-bold tracking-tight">Calls</h1><p className="mt-1 text-sm text-mute">Post-call analysis for ShopKart support. Open a call and run the agents.</p></div>
        {!pub && <button onClick={() => setPaste((v) => !v)} className="flex items-center gap-1.5 rounded-xl border border-line bg-surface px-3.5 py-2 text-sm text-sub hover:bg-surface2"><Upload size={14} />Paste transcript</button>}
      </div>
      {paste && <Paste onDone={(_, callId) => router.push(`/calls/${callId}`)} />}
      {error && <div className="card border-red-200 bg-crit-soft/40 p-4 text-sm text-crit">{error}</div>}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((s, i) => (
          <motion.div key={s.label} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }} className="card flex items-center gap-4 p-4">
            <div className={`grid h-11 w-11 place-items-center rounded-xl ${s.tone}`}><s.icon size={20} /></div>
            <div><div className="text-2xl font-bold leading-none">{s.value}</div><div className="mt-1 text-xs text-mute">{s.label}</div></div>
          </motion.div>))}
      </div>
      <div className="card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3">
          <div className="flex gap-1 rounded-lg bg-surface2 p-1 ring-1 ring-line">
            {FILTERS.map((x) => <button key={x} onClick={() => setF(x)} className={`relative rounded-md px-3 py-1 text-[12.5px] font-medium transition ${f === x ? "text-fg" : "text-mute hover:text-fg"}`}>
              {f === x && <motion.span layoutId="filter" className="absolute inset-0 rounded-md bg-surface shadow-sm ring-1 ring-line" />}<span className="relative">{x}</span></button>)}
          </div>
          <div className="flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-1.5 text-sm focus-within:border-brand focus-within:ring-2 focus-within:ring-brand/15">
            <Search size={14} className="text-mute" /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search calls or intents" className="w-64 bg-transparent text-[13px] outline-none placeholder:text-mute" />
          </div>
        </div>
        <div className="grid grid-cols-[2fr_1.3fr_1.2fr_1fr_1.3fr_24px] gap-3 border-b border-line bg-surface2 px-5 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-mute">
          <div>Call</div><div>Intent</div><div>Customer mood</div><div>Compliance</div><div>Status</div><div />
        </div>
        {calls === null && !error && <div className="p-10 text-center text-sm text-mute">Loading calls…</div>}
        {calls?.length === 0 && <div className="p-10 text-center text-sm text-mute">No calls yet. Paste a transcript above, or generate the dataset (Phase 1).</div>}
        {calls && calls.length > 0 && rows.length === 0 && <div className="p-10 text-center text-sm text-mute">No calls match.</div>}
        {rows.map((c, i) => {
          const [label, tone] = STATUS[st(c)];
          const flags = c.run?.flags ?? null;
          return (
            <motion.div key={c.call_id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: Math.min(i * 0.03, 0.4) }}>
              <Link href={`/calls/${c.call_id}`} className="grid grid-cols-[2fr_1.3fr_1.2fr_1fr_1.3fr_24px] items-center gap-3 border-b border-line px-5 py-3.5 transition last:border-0 hover:bg-brand-soft/40">
                <div className="flex items-center gap-3"><Avatar name={c.call_id.replace(/_/g, " ")} />
                  <div><div className="font-mono text-[13.5px] font-semibold">{c.call_id}</div><div className="text-[11.5px] text-mute capitalize">{c.source} · {c.language} · {c.turns} turns</div></div></div>
                <div>{c.run?.intent ? <Chip tone="violet" className="capitalize">{pretty(c.run.intent)}</Chip> : <span className="text-[13px] text-mute">—</span>}</div>
                <div className="text-[13px] capitalize text-sub">{c.run?.sentiment_start ? <>{c.run.sentiment_start} <span className="text-mute">→</span> {c.run.sentiment_end}</> : <span className="text-mute">—</span>}</div>
                <div>{flags === null ? <span className="text-[13px] text-mute">—</span> : flags > 0 ? <span className="flex items-center gap-2 text-[13px]"><span className={`h-2 w-2 rounded-full ${SEV.critical.dot}`} />{flags} flag{flags > 1 ? "s" : ""}</span> : <span className="text-[13px] text-ok">Clean</span>}</div>
                <div><Chip tone={tone} className={st(c) === "awaiting_approval" ? "ring-wait" : ""}>{label}</Chip></div>
                <ChevronRight size={16} className="text-mute" />
              </Link>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
