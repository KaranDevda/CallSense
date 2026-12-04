"use client";
import { use, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, ArrowLeft, Ban, CheckCheck, CheckCircle2, Play, ScrollText, ShieldAlert, Zap } from "lucide-react";
import Pipeline from "@/components/Pipeline";
import TranscriptView, { type Focus } from "@/components/TranscriptView";
import ActionCard, { type Local } from "@/components/ActionCard";
import { Card, Chip, SevChip, Skeleton, Typewriter } from "@/components/ui";
import { ApiError, errMsg, get, post, pretty, str, type Decision, type Turn } from "@/lib/api";
import { RULES } from "@/lib/steps";
import { stepStates, useRun } from "@/lib/useRun";

type CallDetail = { call_id: string; customer_id: string | null; transcript: { language: string; turns: Turn[] }; runs: { run_id: string; status: string }[] };
type Writes = Record<string, Record<string, unknown>[]>;

export default function CallPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [call, setCall] = useState<CallDetail | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [runId, setRunId] = useState<string | null>(null);
  const [focus, setFocus] = useState<Focus>(null);
  const [local, setLocal] = useState<Record<number, Local>>({});
  const [msg, setMsg] = useState<string | null>(null);
  const [writes, setWrites] = useState<Writes | null>(null);
  const [busy, setBusy] = useState(false);
  const { run, nodes, error, refresh } = useRun(runId);

  useEffect(() => {
    get<CallDetail>(`/calls/${id}`).then((c) => { setCall(c); setRunId(c.runs[0]?.run_id ?? null); })
      .catch((e) => (e instanceof ApiError && e.status === 404 ? setNotFound(true) : setMsg(errMsg(e))));
  }, [id]);

  const res = run?.result ?? null;
  const steps = useMemo(() => stepStates(run, nodes), [run, nodes]);
  const pending = run?.status === "awaiting_approval" ? run.pending_actions : [];
  const completed = run?.status === "completed";
  const running = !!runId && (!run || run.status === "running");

  useEffect(() => { setLocal({}); setWrites(null); }, [runId]);
  useEffect(() => { if (completed && runId) get<Writes>(`/runs/${runId}/writes`).then(setWrites).catch(() => {}); }, [completed, runId]);

  const start = useCallback(async () => {
    setMsg(null); setFocus(null);
    try { const r = await post<{ run_id: string }>("/runs", { call_id: id }); setRunId(r.run_id); }
    catch (e) { setMsg(errMsg(e)); }
  }, [id]);

  const decided = Object.values(local);
  const approvedN = decided.filter((d) => d.status === "approved").length;
  const undecided = pending.length - decided.length;
  const submit = async () => {
    if (!runId) return;
    setBusy(true); setMsg(null);
    const decisions: Decision[] = pending.map((a, i) => {
      const d = local[i];
      if (d.status === "rejected") return { index: i, decision: "reject", decided_by: "dashboard-reviewer" };
      return d.edited ? { index: i, decision: "edit", args: d.args, decided_by: "dashboard-reviewer" } : { index: i, decision: "approve", decided_by: "dashboard-reviewer" };
    });
    try { await post(`/approvals/${runId}`, { decisions }); await refresh(); }
    catch (e) {
      setMsg(e instanceof ApiError && e.status === 409 ? "Someone already decided this run. Refreshing." : errMsg(e));
      if (e instanceof ApiError && e.status === 409) await refresh();
    } finally { setBusy(false); }
  };

  if (notFound) return <div className="card p-10 text-center text-sm text-mute">No such call. <Link href="/" className="text-brand">Back to calls</Link></div>;
  if (!call) return <div className="card p-10 text-sm text-mute">{msg ?? "Loading…"}</div>;

  const turns = res?.transcript?.turns ?? call.transcript.turns;
  const flags = res?.compliance ?? [];
  const actions = pending.length ? pending : res?.proposed_actions ?? [];
  const idle = !runId;
  const entities = Object.entries(res?.extraction?.entities ?? {}).filter(([, v]) => v !== null);
  const agentErrors = res?.errors ?? [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link href="/" className="mb-1 inline-flex items-center gap-1 text-xs text-mute hover:text-fg"><ArrowLeft size={12} />All calls</Link>
          <h1 className="flex flex-wrap items-center gap-3 font-mono text-[22px] font-bold tracking-tight">{id}<Chip>{call.transcript.language}</Chip>
            {res?.extraction && <Chip tone="violet" className="font-sans capitalize">{pretty(res.extraction.intent)}</Chip>}</h1>
          <p className="mt-1 text-[12px] text-mute">{call.customer_id ? `customer ${call.customer_id} · ` : "no customer linked · "}{runId ? `run ${runId} · ${run?.status ?? "…"}` : "no run yet"}</p>
        </div>
        <div className="flex gap-2">
          {runId && run && run.status !== "running" && <Link href={`/trace/${runId}`} className="flex items-center gap-1.5 rounded-xl border border-line bg-surface px-3.5 py-2 text-sm text-sub hover:bg-surface2"><ScrollText size={14} />Trace</Link>}
          <button disabled={running || run?.status === "awaiting_approval"} onClick={start}
            className="flex items-center gap-2 rounded-xl bg-brand px-5 py-2 text-sm font-semibold text-white shadow-sm shadow-brand/30 transition hover:bg-indigo-700 active:scale-95 disabled:opacity-50"><Play size={14} fill="currentColor" />{idle ? "Run agents" : "Run again"}</button>
        </div>
      </div>

      {(msg || error) && <div className="card flex items-start gap-2 border-red-200 bg-crit-soft/40 p-3 text-sm text-crit"><AlertTriangle size={16} className="mt-0.5 shrink-0" />{msg ?? error}</div>}
      {run?.status === "failed" && <div className="card flex items-start gap-2 border-red-200 bg-crit-soft/40 p-3 text-sm text-crit"><AlertTriangle size={16} className="mt-0.5 shrink-0" /><div><b>The run failed.</b> {run.error ?? ""}<div className="mt-0.5 text-xs text-sub">Nothing was written to the CRM. Check the API key in .env, then run again.</div></div></div>}
      {agentErrors.length > 0 && <div className="card border-amber-200 bg-warn-soft/50 p-3 text-sm text-warn"><b>Partial result.</b> Some agents failed after their retry; the reviewer should treat the missing parts as unknown:<ul className="mt-1 list-disc pl-5 font-mono text-xs">{agentErrors.map((e, i) => <li key={i}>{e}</li>)}</ul></div>}

      <Pipeline steps={steps} idle={idle} />

      <div className="grid gap-5 lg:grid-cols-[1.05fr_1fr]">
        <TranscriptView turns={turns} focus={focus}
          flags={flags.map((f) => ({ turn: f.turn_index, quote: f.evidence_quote, severity: f.severity }))}
          evidence={actions.map((a) => ({ turn: a.turn_index, quote: a.evidence_quote }))} />

        <div className="space-y-4">
          <Card title="Summary" right={res?.summary ? <Chip className="capitalize">{res.summary.sentiment_start} → {res.summary.sentiment_end}</Chip> : null}>
            {res?.summary ? <p className="text-[13.5px] leading-relaxed text-sub"><Typewriter text={res.summary.summary} /></p> : idle ? <p className="text-sm text-mute">Run the agents to see the summary.</p> : agentErrors.some((e) => e.startsWith("summary")) ? <p className="text-sm text-crit">Summary agent failed.</p> : steps.summary === "skipped" ? <p className="text-sm text-mute">Not produced.</p> : <Skeleton />}
          </Card>

          <Card title="Extracted entities">
            {res?.extraction ? (entities.length ? (
              <div className="grid grid-cols-2 gap-2">
                {entities.map(([k, v], i) => (
                  <motion.div key={k} initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: i * 0.08 }} className="rounded-lg border border-line bg-surface2 px-3 py-2">
                    <div className="font-mono text-[10px] uppercase text-mute">{pretty(k)}</div><div className="text-sm font-semibold">{String(v)}</div>
                  </motion.div>))}
              </div>) : <p className="text-sm text-mute">No entities found.</p>
            ) : idle ? <p className="text-sm text-mute">—</p> : steps.extractor === "failed" ? <p className="text-sm text-crit">Extractor failed.</p> : <Skeleton lines={2} />}
          </Card>

          <Card title="Compliance flags" right={steps.compliance === "done" ? <Chip tone={flags.length ? "crit" : "ok"}>{flags.length ? `${flags.length} flagged` : "clean"}</Chip> : null}>
            {steps.compliance === "done" ? (
              flags.length ? (
                <div className="space-y-2">
                  {flags.map((f, i) => (
                    <motion.button key={f.rule_id + i} initial={{ opacity: 0, x: 14 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.12 }} onClick={() => setFocus({ turn: f.turn_index, quote: f.evidence_quote })}
                      className="w-full rounded-xl border border-line bg-surface p-3 text-left shadow-sm transition hover:border-brand/40 hover:bg-brand-soft/30">
                      <div className="flex items-center gap-2"><ShieldAlert size={14} className="text-crit" /><b className="font-mono text-sm">{f.rule_id}</b><SevChip sev={f.severity} /><span className="ml-auto text-[11px] text-mute">conf {f.confidence.toFixed(2)}</span></div>
                      <div className="mt-1 text-xs text-mute">{RULES[f.rule_id]}</div>
                      <div className="mt-1.5 text-[12.5px] italic text-sub">“{f.evidence_quote}” <span className="not-italic text-mute">· turn {f.turn_index} · click to locate</span></div>
                    </motion.button>))}
                </div>) : <p className="flex items-center gap-2 text-sm text-ok"><CheckCircle2 size={15} />No violations found.</p>
            ) : steps.compliance === "failed" ? <p className="text-sm text-crit">Compliance agent failed. Do not assume the call is clean.</p> : steps.compliance === "skipped" ? <p className="text-sm text-mute">{idle ? "—" : "Skipped by triage."}</p> : <Skeleton lines={3} />}
          </Card>

          {(res?.rejected_by_guardrails.length ?? 0) > 0 && (
            <Card title="Blocked by guardrails (code)" delay={0.1}>
              <div className="space-y-2">{res!.rejected_by_guardrails.map((r, i) => (
                <div key={i} className="flex gap-2 rounded-lg border border-red-200 bg-crit-soft/50 p-3 text-xs"><Ban size={14} className="mt-0.5 shrink-0 text-crit" />
                  <div><code className="font-mono font-medium text-crit">{r.action.tool}</code> <Chip tone="crit">{r.code}</Chip><div className="mt-0.5 text-sub">{r.reason}</div></div></div>))}</div>
            </Card>
          )}

          <Card title="Proposed actions" right={run?.status === "awaiting_approval" ? <Chip tone="warn" className="ring-wait">awaiting your approval</Chip> : null}>
            {steps.guardrails === "done" || run?.status === "awaiting_approval" || completed ? (
              actions.length ? (
                <div className="space-y-3">
                  {actions.map((a, i) => (
                    <ActionCard key={i} a={a} d={local[i] ?? { status: "pending" }} locked={!pending.length || busy}
                      onDecide={(d) => setLocal((s) => ({ ...s, [i]: d }))} onFocus={() => setFocus({ turn: a.turn_index, quote: a.evidence_quote })} />))}
                  {pending.length > 0 && (
                    <div className="flex flex-wrap items-center gap-2 border-t border-line pt-3">
                      <button onClick={() => setLocal(Object.fromEntries(pending.map((_, i) => [i, local[i] ?? { status: "approved" }])))} className="flex items-center gap-1 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-medium text-sub hover:bg-surface2"><CheckCheck size={13} />Approve all pending</button>
                      <button disabled={undecided > 0 || busy} onClick={submit} className="ml-auto flex items-center gap-1.5 rounded-xl bg-brand px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 active:scale-95 disabled:cursor-not-allowed disabled:opacity-40"><Zap size={14} />{busy ? "Submitting…" : `Submit decisions (${approvedN} approved)`}</button>
                    </div>)}
                </div>) : <p className="text-sm text-mute">No actions proposed.</p>
            ) : idle ? <p className="text-sm text-mute">—</p> : running ? <Skeleton lines={4} /> : <p className="text-sm text-mute">No actions.</p>}
          </Card>

          <AnimatePresence>
            {completed && (res?.approvals.length ?? 0) > 0 && (
              <Card title="Decisions and CRM writes" right={<Chip tone="ok">{res!.executed.filter((e) => e.ok).length} written</Chip>}>
                <div className="space-y-1.5 font-mono text-[11.5px] text-fg">
                  {res!.approvals.map((a) => {
                    const ex = res!.executed.find((e) => e.index === a.index);
                    return (
                      <div key={a.index} className="flex items-center gap-2 rounded-md border border-line bg-surface2 px-3 py-1.5">
                        <span className={a.decision === "reject" ? "font-bold text-crit" : "font-bold text-ok"}>{a.decision === "reject" ? "✗" : ex?.ok ? "✓" : "!"}</span><span>{a.tool}</span>
                        <span className="truncate text-mute">{a.decision}{a.note ? ` · ${a.note}` : ""}{ex?.error ? ` · ${ex.error.message}` : ""}</span><span className="ml-auto shrink-0 text-mute">approval #{a.approval_id} · {a.decided_by}</span>
                      </div>);
                  })}
                </div>
                {writes && Object.entries(writes).some(([, rows]) => rows.length) && (
                  <div className="mt-3 border-t border-line pt-3">
                    <div className="mb-1.5 text-xs font-semibold text-sub">Rows now in the CRM tables</div>
                    {Object.entries(writes).flatMap(([table, rows]) => rows.map((r, i) => (
                      <div key={table + i} className="truncate font-mono text-[11px] text-mute"><b className="text-fg">{table}</b> {Object.entries(r).map(([k, v]) => `${k}=${str(v)}`).join(" · ")}</div>)))}
                  </div>)}
              </Card>)}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
}
