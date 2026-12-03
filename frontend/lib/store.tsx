"use client";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { CALLS, STEPS, type StepKey } from "./demo";

export type StepState = "pending" | "running" | "done" | "paused" | "skipped";
export type Decision = { status: "pending" | "approved" | "rejected"; edited?: boolean; args?: Record<string, string> };
export type Executed = { id: string; tool: string; args: Record<string, string>; approvalId: number };
export type Run = {
  phase: "idle" | "running" | "paused" | "executing" | "done";
  steps: Record<StepKey, StepState>;
  decisions: Record<string, Decision>;
  executed: Executed[];
};

const blank = (): Run => ({
  phase: "idle",
  steps: Object.fromEntries(STEPS.map((s) => [s.key, "pending"])) as Record<StepKey, StepState>,
  decisions: {}, executed: [],
});

type Ctx = {
  runs: Record<string, Run>;
  start: (id: string) => void;
  reset: (id: string) => void;
  decide: (id: string, actionId: string, d: Decision) => void;
  execute: (id: string) => void;
  approvePending: (id: string) => void;
};
const C = createContext<Ctx | null>(null);
let approvalCounter = 100;

export function Provider({ children }: { children: ReactNode }) {
  const [runs, setRuns] = useState<Record<string, Run>>(() => Object.fromEntries(CALLS.map((c) => [c.id, blank()])));
  const timers = useRef<number[]>([]);
  const runsRef = useRef(runs);
  runsRef.current = runs;
  useEffect(() => () => timers.current.forEach(clearTimeout), []);

  const patch = useCallback((id: string, fn: (r: Run) => Run) => setRuns((s) => ({ ...s, [id]: fn(s[id]) })), []);
  const setStep = useCallback((id: string, k: StepKey, v: StepState) => patch(id, (r) => ({ ...r, steps: { ...r.steps, [k]: v } })), [patch]);
  const after = useCallback((ms: number, fn: () => void) => { timers.current.push(window.setTimeout(fn, ms)); }, []);
  const ms = (k: StepKey) => STEPS.find((s) => s.key === k)!.ms;

  const start = useCallback((id: string) => {
    const call = CALLS.find((c) => c.id === id)!;
    patch(id, () => ({ ...blank(), phase: "running" }));
    let t = 0;
    const run = (k: StepKey, dur = ms(k)) => { after(t, () => setStep(id, k, "running")); after(t + dur, () => setStep(id, k, "done")); return dur; };
    t += run("ingest") + 80;
    t += run("triage") + 80;
    if (call.skipAgents) {
      after(t, () => {
        (["extractor", "compliance", "summary", "planner", "guardrails", "approval", "execute"] as StepKey[]).forEach((k) => setStep(id, k, "skipped"));
      });
      t += 300;
      run("store"); after(t + ms("store"), () => patch(id, (r) => ({ ...r, phase: "done" })));
      return;
    }
    const par = Math.max(ms("extractor"), ms("compliance"), ms("summary"));
    (["extractor", "compliance", "summary"] as StepKey[]).forEach((k) => run(k, ms(k)));
    t += par + 80;
    t += run("planner") + 80;
    t += run("guardrails") + 80;
    after(t, () => patch(id, (r) => ({
      ...r, phase: "paused", steps: { ...r.steps, approval: "paused" },
      decisions: Object.fromEntries(call.actions.map((a) => [a.id, { status: "pending" } as Decision])),
    })));
  }, [after, patch, setStep]);

  const reset = useCallback((id: string) => patch(id, () => blank()), [patch]);
  const decide = useCallback((id: string, actionId: string, d: Decision) =>
    patch(id, (r) => ({ ...r, decisions: { ...r.decisions, [actionId]: d } })), [patch]);

  const approvePending = useCallback((id: string) => patch(id, (r) => ({
    ...r, decisions: Object.fromEntries(Object.entries(r.decisions).map(([k, v]) => [k, v.status === "pending" ? { ...v, status: "approved" as const } : v])),
  })), [patch]);

  const execute = useCallback((id: string) => {
    const call = CALLS.find((c) => c.id === id)!;
    setRuns((s) => {
      const r = s[id];
      return { ...s, [id]: { ...r, phase: "executing", steps: { ...r.steps, approval: "done", execute: "running" } } };
    });
    let delay = 500;
    const approved = call.actions.filter((a) => {
      const d = runsRef.current[id]?.decisions[a.id];
      return d?.status === "approved";
    });
    approved.forEach((a) => {
      after(delay, () => patch(id, (r) => ({
        ...r, executed: [...r.executed, { id: a.id, tool: a.tool, args: r.decisions[a.id].args ?? a.args, approvalId: ++approvalCounter }],
      })));
      delay += 600;
    });
    after(delay + 200, () => setStep(id, "execute", "done"));
    after(delay + 300, () => setStep(id, "store", "running"));
    after(delay + 800, () => { setStep(id, "store", "done"); patch(id, (r) => ({ ...r, phase: "done" })); });
  }, [after, patch, setStep]);

  const value = useMemo(() => ({ runs, start, reset, decide, execute, approvePending }), [runs, start, reset, decide, execute, approvePending]);
  return <C.Provider value={value}>{children}</C.Provider>;
}

export function useStore() {
  const v = useContext(C);
  if (!v) throw new Error("Provider missing");
  return v;
}
