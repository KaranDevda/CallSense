"use client";
import { motion } from "framer-motion";
import { Check, CircleSlash, Cpu, FileText, GitBranch, Hand, Loader2, Scale, Search, ShieldCheck, Database, Wrench, type LucideIcon } from "lucide-react";
import { STEPS, type StepKey } from "@/lib/demo";
import type { StepState } from "@/lib/store";

const ICON: Record<StepKey, LucideIcon> = {
  ingest: FileText, triage: GitBranch, extractor: Search, compliance: Scale, summary: Cpu,
  planner: Wrench, guardrails: ShieldCheck, approval: Hand, execute: Wrench, store: Database,
};
const step = (k: StepKey) => STEPS.find((s) => s.key === k)!;

function Node({ k, state }: { k: StepKey; state: StepState }) {
  const s = step(k), Icon = ICON[k];
  const tone =
    state === "running" ? "border-teal bg-teal/10 pulse-teal" :
    state === "done" ? "border-teal/40 bg-panel2" :
    state === "paused" ? "border-amber bg-amber/10 pulse-amber" :
    state === "skipped" ? "border-line bg-panel/40 opacity-40" : "border-line bg-panel/60 opacity-70";
  return (
    <motion.div layout animate={{ scale: state === "running" || state === "paused" ? 1.03 : 1 }} className={`relative w-[126px] rounded-xl border px-3 py-2.5 transition-colors ${tone}`}>
      <div className="flex items-center gap-2">
        <span className={`grid h-6 w-6 place-items-center rounded-md ${state === "paused" ? "bg-amber text-ink" : state === "done" ? "bg-teal text-ink" : "bg-white/10 text-mute"}`}>
          {state === "running" ? <Loader2 size={14} className="animate-spin text-teal" /> : state === "done" ? <Check size={14} strokeWidth={3} /> : state === "skipped" ? <CircleSlash size={13} /> : <Icon size={14} />}
        </span>
        <span className="text-[13px] font-semibold leading-tight">{s.label}</span>
      </div>
      <div className="mt-1.5 truncate text-[10.5px] text-mute">{state === "paused" ? "waiting for reviewer" : state === "skipped" ? "skipped by triage" : s.sub}</div>
    </motion.div>
  );
}

function Link({ active }: { active: boolean }) {
  return (
    <svg width="26" height="12" className="shrink-0"><line x1="0" y1="6" x2="22" y2="6" stroke={active ? "#2dd4bf" : "#263059"} strokeWidth="2" className={active ? "flow-line" : ""} /><path d="M18 2l6 4-6 4" fill="none" stroke={active ? "#2dd4bf" : "#263059"} strokeWidth="2" /></svg>
  );
}

export default function Pipeline({ steps, idle }: { steps: Record<StepKey, StepState>; idle: boolean }) {
  const on = (k: StepKey) => steps[k] === "running" || steps[k] === "done" || steps[k] === "paused";
  return (
    <div className="card overflow-x-auto px-4 pb-4 pt-7">
      <div className="flex min-w-max items-center">
        <Node k="ingest" state={steps.ingest} /><Link active={on("triage")} />
        <Node k="triage" state={steps.triage} /><Link active={on("extractor")} />
        <div className="relative flex flex-col gap-2">
          <span className="absolute -top-3.5 left-1 text-[9px] font-bold uppercase tracking-widest text-mute">parallel</span>
          {(["extractor", "compliance", "summary"] as StepKey[]).map((k) => <Node key={k} k={k} state={steps[k]} />)}
        </div>
        <Link active={on("planner")} />
        <Node k="planner" state={steps.planner} /><Link active={on("guardrails")} />
        <Node k="guardrails" state={steps.guardrails} /><Link active={on("approval")} />
        <Node k="approval" state={steps.approval} /><Link active={on("execute")} />
        <Node k="execute" state={steps.execute} /><Link active={on("store")} />
        <Node k="store" state={steps.store} />
      </div>
      {idle && <div className="mt-3 text-xs text-mute">Press <b className="text-teal">Run agents</b> to watch the graph execute.</div>}
    </div>
  );
}
