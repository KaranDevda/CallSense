"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { API, ApiError, get, type Run, type TraceNode } from "./api";
import { NODE_TO_STEP, STEPS, type StepKey, type StepState } from "./steps";

type NodeEvent = { type: "node"; node: string; status: "running" | "ok" | "error" };

/** Follow one run: live node events over SSE, plus the full run object when it settles. */
export function useRun(runId: string | null) {
  const [run, setRun] = useState<Run | null>(null);
  const [nodes, setNodes] = useState<Record<string, "running" | "ok" | "error">>({});
  const [error, setError] = useState<string | null>(null);
  const es = useRef<EventSource | null>(null);

  const load = useCallback(async () => {
    if (!runId) return;
    try { setRun(await get<Run>(`/runs/${runId}`)); setError(null); }
    catch (e) { setError(e instanceof ApiError ? e.message : String(e)); }
  }, [runId]);

  const follow = useCallback(() => {
    es.current?.close();
    if (!runId) return;
    setNodes({});
    const src = new EventSource(`${API}/runs/${runId}/events`);
    es.current = src;
    src.onmessage = (m) => {
      const ev = JSON.parse(m.data);
      if (ev.type === "node") { const n = ev as NodeEvent; setNodes((s) => ({ ...s, [n.node]: n.status })); }
      else { src.close(); load(); }  // run settled (paused / completed / failed)
    };
    src.onerror = () => { src.close(); load(); };
  }, [runId, load]);

  useEffect(() => {
    setRun(null);
    if (!runId) return;
    load();
    follow();
    return () => es.current?.close();
  }, [runId, load, follow]);

  // after the reviewer decides, re-attach so the execute/store steps animate
  const refresh = useCallback(async () => { await load(); follow(); }, [load, follow]);
  return { run, nodes, error, refresh };
}

export function stepStates(run: Run | null, nodes: Record<string, "running" | "ok" | "error">): Record<StepKey, StepState> {
  const out = Object.fromEntries(STEPS.map((s) => [s.key, "pending"])) as Record<StepKey, StepState>;
  for (const [node, st] of Object.entries(nodes)) {
    const key = NODE_TO_STEP[node] ?? (node as StepKey);
    if (key in out) out[key] = st === "running" ? "running" : st === "error" ? "failed" : "done";
  }
  if (!run) return out;
  const settled = run.status !== "running";
  if (run.status === "awaiting_approval") out.approval = "paused";
  if (settled) for (const s of STEPS) if (out[s.key] === "pending") out[s.key] = "skipped";
  if (run.status === "awaiting_approval") { out.execute = "pending"; out.store = "pending"; }
  const failedAgents = (run.result?.errors ?? []).map((e) => e.split(":")[0]);
  for (const a of failedAgents) if (a in out) out[a as StepKey] = "failed";
  return out;
}

export type { TraceNode };
