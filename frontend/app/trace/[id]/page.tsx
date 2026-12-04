"use client";
import { use, useEffect, useState } from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import { ArrowLeft } from "lucide-react";
import { Chip } from "@/components/ui";
import { errMsg, get, type Run, type Trace } from "@/lib/api";

const barColor = (node: string, status: string) =>
  status === "error" ? "bg-red-500" : node === "await_approval" ? "bg-amber-400" : node === "guardrails" ? "bg-rose-400" : "bg-gradient-to-r from-indigo-500 to-violet-500";

export default function TracePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [t, setT] = useState<Trace | null>(null);
  const [run, setRun] = useState<Run | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    get<Trace>(`/runs/${id}/trace`).then(setT).catch((e) => setErr(errMsg(e)));
    get<Run>(`/runs/${id}`).then(setRun).catch(() => {});
  }, [id]);
  if (err) return <div className="card p-6 text-sm text-crit">{err}</div>;
  if (!t) return <div className="card p-6 text-sm text-mute">Loading trace…</div>;
  const max = Math.max(1, ...t.nodes.map((n) => n.latency_ms ?? 0));
  const t0 = t.nodes.length ? new Date(t.nodes[0].started_at).getTime() : 0;
  return (
    <div className="space-y-5">
      <div><Link href={run ? `/calls/${run.call_id}` : "/"} className="mb-1 inline-flex items-center gap-1 text-xs text-mute hover:text-fg"><ArrowLeft size={12} />{run?.call_id ?? "calls"}</Link>
        <h1 className="text-[22px] font-bold tracking-tight">Trace timeline</h1>
        <p className="mt-1 text-sm text-mute">Every step of run <span className="font-mono">{id}</span>: model, prompt version, tokens, cost and latency, read from the traces table. Cached model calls report the original call&apos;s cost and latency.</p></div>
      <div className="grid gap-4 sm:grid-cols-4">
        {[["Model calls", t.totals.llm_calls], ["Tokens in / out", `${t.totals.tokens_in} / ${t.totals.tokens_out}`], ["Cost (₹)", t.totals.cost_inr.toFixed(3)], ["Status", run?.status ?? "—"]].map(([k, v]) => (
          <div key={String(k)} className="card p-4"><div className="text-xs text-mute">{k}</div><div className="mt-1 text-xl font-bold">{v}</div></div>))}
      </div>
      <div className="card p-5">
        <div className="space-y-2.5">
          {t.nodes.map((n, i) => (
            <div key={n.id} className="grid grid-cols-[190px_1fr_150px] items-center gap-4">
              <div><div className="text-sm font-semibold">{n.node}</div><div className="truncate text-[11px] text-mute">{n.prompt_version ?? "code"}{n.model ? ` · ${n.model}` : ""}</div></div>
              <div className="relative h-6 rounded-md bg-surface2 ring-1 ring-line">
                <motion.div initial={{ width: 0 }} animate={{ width: `${Math.max(((n.latency_ms ?? 0) / max) * 100, 1.5)}%` }} transition={{ duration: 0.6, delay: i * 0.05 }} className={`h-6 rounded-md ${barColor(n.node, n.status)}`} />
                {n.node === "await_approval" && !!(n.detail as { waiting_for_human?: boolean } | null)?.waiting_for_human && <span className="absolute left-2 top-1 text-[10px] font-bold text-amber-950">paused for a human (not timed)</span>}
              </div>
              <div className="text-right font-mono text-[11px] text-mute">{n.latency_ms ?? "…"} ms · ₹{n.cost_inr.toFixed(3)}<div>+{Math.round((new Date(n.started_at).getTime() - t0) / 100) / 10}s</div></div>
            </div>))}
        </div>
      </div>
      <div className="card p-5">
        <h3 className="mb-3 flex items-center gap-2 text-[13px] font-semibold">Write tool calls <Chip tone="neutral">only after approval</Chip></h3>
        {t.write_calls.length ? t.write_calls.map((w, i) => (
          <div key={i} className="font-mono text-xs text-fg">{w.tool} · {w.status}{w.error_code ? ` (${w.error_code})` : ""} · approved by {w.approved_by}</div>)) : <p className="text-sm text-mute">No write tools executed for this run.</p>}
      </div>
    </div>
  );
}
