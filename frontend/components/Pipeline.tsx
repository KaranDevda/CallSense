"use client";
import { motion } from "framer-motion";
import { AlertTriangle, Check, CircleSlash, Cpu, Database, FileText, GitBranch, Hand, Loader2, Scale, Search, ShieldCheck, Wrench, type LucideIcon } from "lucide-react";
import { STEPS, type StepKey, type StepState } from "@/lib/steps";

const ICON: Record<StepKey, LucideIcon> = {
  ingest: FileText, triage: GitBranch, extractor: Search, compliance: Scale, summary: Cpu,
  planner: Wrench, guardrails: ShieldCheck, approval: Hand, execute: Wrench, store: Database,
};
const step = (k: StepKey) => STEPS.find((s) => s.key === k)!;

function Node({ k, state }: { k: StepKey; state: StepState }) {
  const s = step(k), Icon = ICON[k];
  const tone =
    state === "running" ? "border-brand bg-brand-soft ring-run" :
    state === "done" ? "border-green-300 bg-surface" :
    state === "paused" ? "border-amber-400 bg-amber-50 ring-wait" :
    state === "failed" ? "border-red-300 bg-crit-soft/50" :
    state === "skipped" ? "border-line bg-surface2 opacity-50" : "border-line bg-surface";
  const badge =
    state === "running" ? "bg-brand text-white" : state === "done" ? "bg-green-600 text-white" : state === "paused" ? "bg-amber-500 text-white" : state === "failed" ? "bg-crit text-white" : "bg-slate-100 text-mute";
  return (
    <motion.div animate={{ scale: state === "running" || state === "paused" ? 1.04 : 1 }} className={`w-[112px] rounded-xl border px-2.5 py-2 shadow-sm transition-colors ${tone}`}>
      <div className="flex items-center gap-2">
        <span className={`grid h-6 w-6 shrink-0 place-items-center rounded-md ${badge}`}>
          {state === "running" ? <Loader2 size={13} className="animate-spin" /> : state === "done" ? <Check size={13} strokeWidth={3} /> : state === "skipped" ? <CircleSlash size={12} /> : state === "failed" ? <AlertTriangle size={12} /> : <Icon size={13} />}
        </span>
        <span className="text-[12.5px] font-semibold leading-tight text-fg">{s.label}</span>
      </div>
      <div className="mt-1 truncate text-[10.5px] text-mute">{state === "paused" ? "waiting for reviewer" : state === "skipped" ? "not run" : state === "failed" ? "failed - see below" : s.sub}</div>
    </motion.div>
  );
}

function Link({ active }: { active: boolean }) {
  const c = active ? "#4f46e5" : "#cbd2e1";
  return <svg width="20" height="12" className="shrink-0"><line x1="0" y1="6" x2="16" y2="6" stroke={c} strokeWidth="2" className={active ? "flow-line" : ""} /><path d="M12 2l6 4-6 4" fill="none" stroke={c} strokeWidth="2" /></svg>;
}

export default function Pipeline({ steps, idle }: { steps: Record<StepKey, StepState>; idle: boolean }) {
  const on = (k: StepKey) => steps[k] === "running" || steps[k] === "done" || steps[k] === "paused";
  return (
    <div className="card overflow-x-auto px-4 pb-4 pt-6">
      <div className="flex min-w-max items-center">
        <Node k="ingest" state={steps.ingest} /><Link active={on("triage")} />
        <Node k="triage" state={steps.triage} /><Link active={on("extractor")} />
        <div className="relative flex flex-col gap-2 rounded-xl bg-surface2 p-2 ring-1 ring-line">
          <span className="absolute -top-2.5 left-2 rounded bg-surface px-1 text-[9px] font-bold uppercase tracking-widest text-mute">in parallel</span>
          {(["extractor", "compliance", "summary"] as StepKey[]).map((k) => <Node key={k} k={k} state={steps[k]} />)}
        </div>
        <Link active={on("planner")} />
        <Node k="planner" state={steps.planner} /><Link active={on("guardrails")} />
        <Node k="guardrails" state={steps.guardrails} /><Link active={on("approval")} />
        <Node k="approval" state={steps.approval} /><Link active={on("execute")} />
        <Node k="execute" state={steps.execute} /><Link active={on("store")} />
        <Node k="store" state={steps.store} />
      </div>
      {idle && <div className="mt-3 text-xs text-mute">Press <b className="text-brand">Run agents</b> to watch the graph execute.</div>}
    </div>
  );
}
