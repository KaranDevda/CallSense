"use client";
import { use, useState } from "react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import { ArrowLeft, Ban, CheckCheck, CheckCircle2, Play, RotateCcw, ScrollText, ShieldAlert, Zap } from "lucide-react";
import Pipeline from "@/components/Pipeline";
import TranscriptView, { type Focus } from "@/components/TranscriptView";
import ActionCard from "@/components/ActionCard";
import { Card, Chip, SevChip, Skeleton, Typewriter } from "@/components/ui";
import { CALLS } from "@/lib/demo";
import { useStore } from "@/lib/store";

export default function CallPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const call = CALLS.find((c) => c.id === id);
  const { runs, start, reset, decide, execute, approvePending } = useStore();
  const [focus, setFocus] = useState<Focus>(null);
  if (!call) return notFound();
  const run = runs[id];
  const idle = run.phase === "idle";
  const st = run.steps;
  const decided = Object.values(run.decisions);
  const pendingN = decided.filter((d) => d.status === "pending").length;
  const approvedN = decided.filter((d) => d.status === "approved").length;
  const locked = run.phase === "executing" || run.phase === "done";

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link href="/" className="mb-1 inline-flex items-center gap-1 text-xs text-mute hover:text-fg"><ArrowLeft size={12} />All calls</Link>
          <h1 className="flex flex-wrap items-center gap-3 text-[22px] font-bold tracking-tight">{call.customer}<Chip>{call.language}</Chip>
            <Chip tone="violet" className="capitalize">{call.intent.replace(/_/g, " ")}</Chip></h1>
          <p className="mt-1 font-mono text-[12px] text-mute">{call.id} · handled by {call.agent} · {call.duration}</p>
        </div>
        <div className="flex gap-2">
          {!idle && <button onClick={() => { reset(id); setFocus(null); }} className="flex items-center gap-1.5 rounded-xl border border-line bg-surface px-3.5 py-2 text-sm text-sub hover:bg-surface2"><RotateCcw size={14} />Reset</button>}
          {run.phase === "done" && <Link href={`/trace/${id}`} className="flex items-center gap-1.5 rounded-xl border border-line bg-surface px-3.5 py-2 text-sm text-sub hover:bg-surface2"><ScrollText size={14} />Trace</Link>}
          <button disabled={run.phase === "running" || run.phase === "executing"} onClick={() => start(id)}
            className="flex items-center gap-2 rounded-xl bg-brand px-5 py-2 text-sm font-semibold text-white shadow-sm shadow-brand/30 transition hover:bg-indigo-700 active:scale-95 disabled:opacity-50"><Play size={14} fill="currentColor" />{idle ? "Run agents" : "Run again"}</button>
        </div>
      </div>

      <Pipeline steps={st} idle={idle} />

      <div className="grid gap-5 lg:grid-cols-[1.05fr_1fr]">
        <TranscriptView call={call} showFlags={st.compliance === "done"} showEvidence={st.guardrails === "done"} focus={focus} />

        <div className="space-y-4">
          <Card title="Summary" right={st.summary === "done" ? <Chip className="capitalize">{call.sentiment[0]} → {call.sentiment[1]}</Chip> : null}>
            {st.summary === "done" ? <p className="text-[13.5px] leading-relaxed text-sub"><Typewriter text={call.summary} /></p> : st.summary === "skipped" ? <p className="text-sm text-mute">{call.summary}</p> : <Skeleton />}
          </Card>

          <Card title="Extracted entities">
            {st.extractor === "done" || st.extractor === "skipped" ? (
              Object.keys(call.entities).length ? (
                <div className="grid grid-cols-2 gap-2">
                  {Object.entries(call.entities).map(([k, v], i) => (
                    <motion.div key={k} initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: i * 0.08 }} className="rounded-lg border border-line bg-surface2 px-3 py-2">
                      <div className="font-mono text-[10px] uppercase text-mute">{k.replace(/_/g, " ")}</div><div className="text-sm font-semibold">{v}</div>
                    </motion.div>))}
                </div>) : <p className="text-sm text-mute">No entities (wrong number).</p>
            ) : <Skeleton lines={2} />}
          </Card>

          <Card title="Compliance flags" right={st.compliance === "done" ? <Chip tone={call.flags.length ? "crit" : "ok"}>{call.flags.length ? `${call.flags.length} flagged` : "clean"}</Chip> : null}>
            {st.compliance === "done" ? (
              call.flags.length ? (
                <div className="space-y-2">
                  {call.flags.map((f, i) => (
                    <motion.button key={f.rule} initial={{ opacity: 0, x: 14 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.12 }} onClick={() => setFocus({ turn: f.turn, quote: f.quote })}
                      className="w-full rounded-xl border border-line bg-surface p-3 text-left shadow-sm transition hover:border-brand/40 hover:bg-brand-soft/30">
                      <div className="flex items-center gap-2"><ShieldAlert size={14} className="text-crit" /><b className="font-mono text-sm">{f.rule}</b><SevChip sev={f.severity} /><span className="ml-auto text-[11px] text-mute">conf {f.confidence.toFixed(2)}</span></div>
                      <div className="mt-1 text-xs text-mute">{f.name}</div>
                      <div className="mt-1.5 text-[12.5px] italic text-sub">“{f.quote}” <span className="not-italic text-mute">· turn {f.turn} · click to locate</span></div>
                    </motion.button>))}
                </div>) : <p className="flex items-center gap-2 text-sm text-ok"><CheckCircle2 size={15} />No violations found.</p>
            ) : st.compliance === "skipped" ? <p className="text-sm text-mute">Skipped by triage.</p> : <Skeleton lines={3} />}
          </Card>

          {st.guardrails === "done" && call.rejected.length > 0 && (
            <Card title="Blocked by guardrails (code)" delay={0.1}>
              <div className="space-y-2">{call.rejected.map((r, i) => (
                <div key={i} className="flex gap-2 rounded-lg border border-red-200 bg-crit-soft/50 p-3 text-xs"><Ban size={14} className="mt-0.5 shrink-0 text-crit" />
                  <div><code className="font-mono font-medium text-crit">{r.tool}</code><div className="mt-0.5 text-sub">{r.reason}</div></div></div>))}</div>
            </Card>
          )}

          <Card title="Proposed actions" right={run.phase === "paused" ? <Chip tone="warn" className="ring-wait">awaiting your approval</Chip> : null}>
            {st.guardrails === "done" ? (
              call.actions.length ? (
                <div className="space-y-3">
                  {call.actions.map((a) => (
                    <ActionCard key={a.id} a={a} d={run.decisions[a.id] ?? { status: "pending" }} locked={locked || !run.decisions[a.id]}
                      onDecide={(d) => decide(id, a.id, d)} onFocus={() => setFocus({ turn: a.evidenceTurn, quote: a.evidence })} />))}
                  {run.phase === "paused" && (
                    <div className="flex flex-wrap items-center gap-2 border-t border-line pt-3">
                      <button onClick={() => approvePending(id)} className="flex items-center gap-1 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-medium text-sub hover:bg-surface2"><CheckCheck size={13} />Approve all pending</button>
                      <button disabled={pendingN > 0} onClick={() => execute(id)} className="ml-auto flex items-center gap-1.5 rounded-xl bg-brand px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 active:scale-95 disabled:cursor-not-allowed disabled:opacity-40"><Zap size={14} />Execute {approvedN} approved</button>
                    </div>)}
                </div>) : <p className="text-sm text-mute">No actions proposed.</p>
            ) : st.guardrails === "skipped" ? <p className="text-sm text-mute">Triage skipped compliance and actions for this wrong-number call.</p> : <Skeleton lines={4} />}
          </Card>

          <AnimatePresence>
            {run.executed.length > 0 && (
              <Card title="CRM writes (simulated)" right={<Chip tone="ok">{run.executed.length} written</Chip>}>
                <div className="space-y-1.5 font-mono text-[11.5px] text-fg">
                  {run.executed.map((e) => (
                    <motion.div key={e.id} initial={{ opacity: 0, x: -12, backgroundColor: "#d9f2e3" }} animate={{ opacity: 1, x: 0, backgroundColor: "#f8f9fc" }} transition={{ duration: 0.8 }} className="flex items-center gap-2 rounded-md border border-line px-3 py-1.5">
                      <span className="font-bold text-ok">✓</span><span>{e.tool}</span><span className="truncate text-mute">{Object.values(e.args).join(" · ")}</span><span className="ml-auto shrink-0 text-mute">approval #{e.approvalId}</span>
                    </motion.div>))}
                </div>
              </Card>)}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
}
