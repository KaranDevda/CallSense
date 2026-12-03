"use client";
import Link from "next/link";
import { useState } from "react";
import { motion } from "framer-motion";
import { CheckCircle2, ChevronRight, ClipboardList, Flag, Phone, Search } from "lucide-react";
import { Avatar, Chip, SEV, type Tone } from "@/components/ui";
import { CALLS } from "@/lib/demo";
import { useStore } from "@/lib/store";

const STATUS: Record<string, [string, Tone]> = {
  idle: ["Not processed", "neutral"], running: ["Agents running", "brand"], paused: ["Awaiting approval", "warn"],
  executing: ["Executing", "brand"], done: ["Completed", "ok"],
};
const FILTERS = ["All", "Needs review", "Completed"] as const;
const ORDER = ["critical", "high", "medium", "low"];

export default function Calls() {
  const { runs } = useStore();
  const [q, setQ] = useState("");
  const [f, setF] = useState<(typeof FILTERS)[number]>("All");
  const rows = CALLS.filter((c) => (c.id + c.customer + c.intent).toLowerCase().includes(q.toLowerCase()))
    .filter((c) => f === "All" || (f === "Needs review" ? runs[c.id].phase === "paused" : runs[c.id].phase === "done"));
  const pending = Object.values(runs).reduce((n, r) => n + Object.values(r.decisions).filter((d) => d.status === "pending").length, 0);
  const processed = CALLS.filter((c) => runs[c.id].steps.compliance === "done");
  const flags = processed.reduce((n, c) => n + c.flags.length, 0);
  const written = Object.values(runs).reduce((n, r) => n + r.executed.length, 0);
  const stats = [
    { label: "Calls in workspace", value: CALLS.length, icon: Phone, tone: "bg-indigo-50 text-indigo-600" },
    { label: "Actions awaiting approval", value: pending, icon: ClipboardList, tone: "bg-amber-50 text-amber-600" },
    { label: "Compliance flags raised", value: flags, icon: Flag, tone: "bg-red-50 text-red-600" },
    { label: "Actions executed", value: written, icon: CheckCircle2, tone: "bg-green-50 text-green-600" },
  ];
  return (
    <div className="space-y-6">
      <div><h1 className="text-[22px] font-bold tracking-tight">Calls</h1><p className="mt-1 text-sm text-mute">Post-call analysis for ShopKart support. Open a call and run the agents.</p></div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((s, i) => (
          <motion.div key={s.label} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }} className="card flex items-center gap-4 p-4">
            <div className={`grid h-11 w-11 place-items-center rounded-xl ${s.tone}`}><s.icon size={20} /></div>
            <div><motion.div key={s.value} initial={{ scale: 1.25 }} animate={{ scale: 1 }} className="text-2xl font-bold leading-none">{s.value}</motion.div><div className="mt-1 text-xs text-mute">{s.label}</div></div>
          </motion.div>))}
      </div>
      <div className="card overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3">
          <div className="flex gap-1 rounded-lg bg-surface2 p-1 ring-1 ring-line">
            {FILTERS.map((x) => <button key={x} onClick={() => setF(x)} className={`relative rounded-md px-3 py-1 text-[12.5px] font-medium transition ${f === x ? "text-fg" : "text-mute hover:text-fg"}`}>
              {f === x && <motion.span layoutId="filter" className="absolute inset-0 rounded-md bg-surface shadow-sm ring-1 ring-line" />}<span className="relative">{x}</span></button>)}
          </div>
          <div className="flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-1.5 text-sm focus-within:border-brand focus-within:ring-2 focus-within:ring-brand/15">
            <Search size={14} className="text-mute" /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search calls, customers, intents" className="w-64 bg-transparent text-[13px] outline-none placeholder:text-mute" />
          </div>
        </div>
        <div className="grid grid-cols-[2.2fr_1.3fr_1.2fr_1fr_1.3fr_24px] gap-3 border-b border-line bg-surface2 px-5 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-mute">
          <div>Call</div><div>Intent</div><div>Customer mood</div><div>Compliance</div><div>Status</div><div />
        </div>
        {rows.length === 0 && <div className="p-10 text-center text-sm text-mute">No calls match.</div>}
        {rows.map((c, i) => {
          const r = runs[c.id], [label, tone] = STATUS[r.phase];
          const top = c.flags.length ? [...c.flags].sort((a, b) => ORDER.indexOf(a.severity) - ORDER.indexOf(b.severity))[0].severity : null;
          const seen = r.steps.compliance === "done";
          return (
            <motion.div key={c.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: i * 0.04 }}>
              <Link href={`/calls/${c.id}`} className="grid grid-cols-[2.2fr_1.3fr_1.2fr_1fr_1.3fr_24px] items-center gap-3 border-b border-line px-5 py-3.5 transition last:border-0 hover:bg-brand-soft/40">
                <div className="flex items-center gap-3"><Avatar name={c.customer} />
                  <div><div className="text-[13.5px] font-semibold">{c.customer}</div><div className="font-mono text-[11.5px] text-mute">{c.id} · {c.language} · {c.duration}</div></div></div>
                <div><Chip tone="violet" className="capitalize">{c.intent.replace(/_/g, " ")}</Chip></div>
                <div className="text-[13px] capitalize text-sub">{c.sentiment[0]} <span className="text-mute">→</span> {c.sentiment[1]}</div>
                <div>{seen ? (top ? <span className="flex items-center gap-2 text-[13px]"><span className={`h-2 w-2 rounded-full ${SEV[top].dot}`} />{c.flags.length} flag{c.flags.length > 1 ? "s" : ""}</span> : <span className="text-[13px] text-ok">Clean</span>) : <span className="text-[13px] text-mute">—</span>}</div>
                <div><Chip tone={tone} className={r.phase === "paused" ? "ring-wait" : ""}>{label}</Chip></div>
                <ChevronRight size={16} className="text-mute" />
              </Link>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
