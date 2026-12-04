"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, Inbox, X } from "lucide-react";
import { Chip } from "@/components/ui";
import { ApiError, errMsg, get, post, str, type Action, type Decision, type Rejected } from "@/lib/api";

type Item = { run_id: string; call_id: string; created_at: string; actions: Action[]; rejected_by_guardrails: Rejected[] };

function RunCard({ item, onDone }: { item: Item; onDone: () => void }) {
  const [d, setD] = useState<Record<number, "approve" | "reject">>({});
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const all = item.actions.length === Object.keys(d).length;
  const submit = async () => {
    setBusy(true); setErr(null);
    const decisions: Decision[] = item.actions.map((_, i) => ({ index: i, decision: d[i], decided_by: "queue-reviewer" }));
    try { await post(`/approvals/${item.run_id}`, { decisions }); onDone(); }
    catch (e) { setErr(errMsg(e)); if (e instanceof ApiError && e.status === 409) onDone(); }
    finally { setBusy(false); }
  };
  return (
    <motion.div layout initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, x: 60 }} className="card p-4">
      <div className="mb-3 flex items-center gap-3">
        <Link href={`/calls/${item.call_id}`} className="font-mono text-sm font-semibold hover:text-brand">{item.call_id}</Link>
        <span className="font-mono text-xs text-mute">run {item.run_id}</span>
        {item.rejected_by_guardrails.length > 0 && <Chip tone="crit">{item.rejected_by_guardrails.length} blocked by guardrails</Chip>}
        <button disabled={!all || busy} onClick={submit} className="ml-auto rounded-xl bg-brand px-4 py-1.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-40">{busy ? "Submitting…" : "Submit decisions"}</button>
      </div>
      <div className="space-y-2">
        {item.actions.map((a, i) => (
          <div key={i} className={`flex flex-wrap items-center gap-3 rounded-lg border p-3 ${d[i] === "approve" ? "border-green-300 bg-ok-soft/50" : d[i] === "reject" ? "border-red-200 bg-crit-soft/40" : "border-line"}`}>
            <div className="min-w-0 flex-1">
              <code className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-xs font-medium">{a.tool}</code>
              <div className="mt-1 text-sm text-sub">{a.reason}</div>
              <div className="mt-0.5 truncate font-mono text-[11px] text-mute">{Object.entries(a.args).map(([k, v]) => `${k}=${str(v)}`).join(" · ")}</div>
              <div className="mt-0.5 text-xs text-brand">“{a.evidence_quote}” · turn {a.turn_index}</div>
            </div>
            <div className="flex gap-2">
              <button onClick={() => setD({ ...d, [i]: "approve" })} className="flex items-center gap-1 rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 active:scale-95"><Check size={13} />Approve</button>
              <button onClick={() => setD({ ...d, [i]: "reject" })} className="flex items-center gap-1 rounded-lg border border-red-200 bg-surface px-3 py-1.5 text-xs font-medium text-crit hover:bg-crit-soft active:scale-95"><X size={13} />Reject</button>
            </div>
          </div>))}
      </div>
      {err && <p className="mt-2 text-sm text-crit">{err}</p>}
      <p className="mt-2 text-xs text-mute">To edit an action&apos;s arguments, open the call.</p>
    </motion.div>
  );
}

export default function Queue() {
  const [items, setItems] = useState<Item[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(() => get<Item[]>("/approvals/pending").then((r) => { setItems(r); setError(null); }).catch((e) => setError(errMsg(e))), []);
  useEffect(() => { load(); const id = setInterval(load, 4000); return () => clearInterval(id); }, [load]);
  return (
    <div className="space-y-6">
      <div><h1 className="text-[22px] font-bold tracking-tight">Review queue</h1><p className="mt-1 text-sm text-mute">Every proposed write waits here for a human. Nothing executes until approved, and the tool server checks the approval again.</p></div>
      {error && <div className="card border-red-200 bg-crit-soft/40 p-4 text-sm text-crit">{error}</div>}
      {items && items.length === 0 ? (
        <div className="card grid place-items-center gap-3 p-16 text-center"><div className="grid h-14 w-14 place-items-center rounded-full bg-brand-soft text-brand"><Inbox size={26} /></div>
          <div className="text-base font-semibold">You&apos;re all caught up</div>
          <p className="max-w-sm text-sm text-mute">Open a call and press <b className="text-brand">Run agents</b>. When the graph pauses, its proposed actions land here.</p>
          <Link href="/" className="mt-2 rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700">Go to calls</Link></div>
      ) : (
        <div className="space-y-3"><AnimatePresence>{(items ?? []).map((it) => <RunCard key={it.run_id} item={it} onDone={load} />)}</AnimatePresence></div>
      )}
    </div>
  );
}
