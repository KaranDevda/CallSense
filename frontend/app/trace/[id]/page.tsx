"use client";
import { use } from "react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { motion } from "framer-motion";
import { ArrowLeft } from "lucide-react";
import { Chip } from "@/components/ui";
import { CALLS, STEPS } from "@/lib/demo";
import { useStore } from "@/lib/store";

// Layout of start offsets: parallel specialists start together after triage.
const ORDER = ["ingest", "triage", "extractor", "compliance", "summary", "planner", "guardrails", "approval", "execute", "store"] as const;

export default function Trace({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const call = CALLS.find((c) => c.id === id);
  const { runs } = useStore();
  if (!call) return notFound();
  const run = runs[id];
  let t = 0; const rows: { key: string; label: string; sub: string; start: number; dur: number }[] = [];
  const dur = (k: string) => STEPS.find((s) => s.key === k)!.ms || 800;
  for (const k of ORDER) {
    const s = STEPS.find((x) => x.key === k)!;
    if (["extractor", "compliance", "summary"].includes(k)) { rows.push({ key: k, label: s.label, sub: s.sub, start: t, dur: dur(k) }); if (k === "summary") t += Math.max(dur("extractor"), dur("compliance"), dur("summary")); continue; }
    rows.push({ key: k, label: s.label, sub: s.sub, start: t, dur: dur(k) }); t += dur(k);
  }
  const total = t;
  return (
    <div className="space-y-5">
      <div><Link href={`/calls/${id}`} className="mb-1 inline-flex items-center gap-1 text-xs text-mute hover:text-white"><ArrowLeft size={12} />{id}</Link>
        <h1 className="text-2xl font-bold">Trace timeline</h1>
        <p className="mt-1 text-sm text-mute">Every step with its model and prompt version. <Chip className="bg-amber/10 text-amber ring-amber/30">Illustrative timings</Chip> Real latency, token and cost figures come from the traces table once the graph is built.</p></div>
      <div className="card p-5">
        {run.phase !== "done" && <p className="mb-4 text-sm text-mute">Run and approve this call to see its trace in context.</p>}
        <div className="space-y-2.5">
          {rows.map((r, i) => (
            <div key={r.key} className="grid grid-cols-[170px_1fr] items-center gap-4">
              <div><div className="text-sm font-semibold">{r.label}</div><div className="truncate text-[11px] text-mute">{r.sub}</div></div>
              <div className="relative h-7 rounded-md bg-ink/60">
                <motion.div initial={{ width: 0 }} animate={{ width: `${(r.dur / total) * 100}%` }} transition={{ duration: 0.7, delay: i * 0.08 }}
                  className={`absolute top-0 h-7 rounded-md ${r.key === "approval" ? "bg-amber/70" : r.key === "guardrails" ? "bg-rose/60" : "bg-gradient-to-r from-teal to-sky"}`} style={{ left: `${(r.start / total) * 100}%` }} />
                {r.key === "approval" && <span className="absolute left-2 top-1.5 text-[10px] font-bold text-ink" style={{ left: `calc(${(r.start / total) * 100}% + 8px)` }}>human wait (not counted)</span>}
              </div>
            </div>))}
        </div>
      </div>
      <div className="card p-5">
        <h3 className="mb-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-mute">Tool calls (this run)</h3>
        {run.executed.length ? run.executed.map((e) => <div key={e.id} className="font-mono text-xs text-white/90">{e.tool} · approval #{e.approvalId} · {Object.values(e.args).join(" · ")}</div>) : <p className="text-sm text-mute">No write tools executed.</p>}
      </div>
    </div>
  );
}
