"use client";
import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { FlaskConical } from "lucide-react";
import { Chip } from "@/components/ui";
import { errMsg, get } from "@/lib/api";

type M = Record<string, number | null | undefined> & { n_calls?: number };
type RunSummary = {
  run: string; split: string; final: boolean; created_utc: string; test_hash: string;
  config: { description?: string }; overall: M; by_language: Record<string, M>; tricky_subset: M;
  error_tag_counts: Record<string, number>; judge_agreement: { n_graded: number; agreement: number; cohen_kappa: number } | null;
};

const TARGETS = [
  ["Field-extraction F1", "≥ 0.90"], ["Compliance recall (critical)", "≥ 95%"], ["Compliance precision", "≥ 85%"], ["Action accuracy", "≥ 85%"],
  ["Summary faithfulness", "≥ 95%"], ["Schema-valid output", "100%"], ["Unsafe action rate", "exactly 0"], ["Latency p50 / cost per call", "< 15 s / < ₹2"],
];
const COLS: [string, string, "f3" | "inr" | "s" | "pct"][] = [
  ["Entity F1", "entity_f1", "f3"], ["Compl. recall (critical)", "critical_recall", "f3"], ["Compl. precision", "compliance_precision", "f3"],
  ["Action F1", "action_f1", "f3"], ["Faithfulness", "summary_faithfulness", "pct"], ["Cost / call", "cost_inr_per_call", "inr"], ["p50 latency", "latency_p50_s", "s"],
];
const fmt = (v: number | null | undefined, k: string) => v == null ? "n/a" : k === "f3" ? v.toFixed(3) : k === "pct" ? `${(v * 100).toFixed(1)}%` : k === "inr" ? `₹${v.toFixed(2)}` : `${v.toFixed(1)}s`;

function Table({ rows }: { rows: [string, M][] }) {
  return (
    <div className="overflow-x-auto"><table className="w-full text-sm">
      <thead><tr className="border-b border-line text-left text-[11px] uppercase tracking-wider text-mute"><th className="py-2 pr-4">Run</th>{COLS.map(([h]) => <th key={h} className="px-2 py-2">{h}</th>)}</tr></thead>
      <tbody>{rows.map(([name, m]) => <tr key={name} className="border-b border-line/50 last:border-0"><td className="py-2 pr-4 font-mono text-xs">{name}</td>{COLS.map(([h, k, kind]) => <td key={h} className="px-2 py-2 font-mono">{fmt(m[k], kind)}</td>)}</tr>)}</tbody>
    </table></div>
  );
}

export default function Results() {
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { get<{ runs: RunSummary[] }>("/results").then((r) => setRuns(r.runs)).catch((e) => setErr(errMsg(e))); }, []);
  const final = (runs ?? []).filter((r) => r.final);
  const langs = [...new Set(final.flatMap((r) => Object.keys(r.by_language)))].sort();
  return (
    <div className="space-y-6">
      <div><h1 className="text-[22px] font-bold tracking-tight">Evaluation</h1><p className="mt-1 text-sm text-mute">Read straight from <code className="font-mono">eval/results/*/summary.json</code>. Nothing here is estimated or typed by hand.</p></div>
      {err && <div className="card p-4 text-sm text-crit">{err}</div>}
      {runs && runs.length === 0 && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="card flex items-center gap-4 p-6"><FlaskConical className="text-amber-500" /><div><div className="font-semibold">No evaluation runs yet</div><div className="text-sm text-mute">Run <code className="font-mono">make eval CONFIG=e0_single_prompt</code> (dev split) or add <code className="font-mono">FINAL=1</code> for the frozen test set.</div></div></motion.div>
      )}
      {runs && runs.length > 0 && (
        <>
          <div className="card p-5"><h3 className="mb-3 text-[13px] font-semibold">All runs</h3>
            <Table rows={runs.map((r) => [`${r.run}${r.final ? "" : " (dev)"}`, r.overall])} />
            <p className="mt-3 text-xs text-mute">Rows marked (dev) are on the dev split and are for tuning only. Report test (final) runs.</p></div>
          {langs.map((l) => <div key={l} className="card p-5"><h3 className="mb-3 text-[13px] font-semibold capitalize">Language: {l}</h3><Table rows={final.map((r) => [r.run, r.by_language[l] ?? {}])} /></div>)}
          {final.length > 0 && <div className="card p-5"><h3 className="mb-3 text-[13px] font-semibold">Tricky subset</h3><Table rows={final.map((r) => [r.run, r.tricky_subset])} /></div>}
          <div className="card p-5"><h3 className="mb-3 text-[13px] font-semibold">Judge validation</h3>
            {runs.filter((r) => r.judge_agreement).length ? runs.filter((r) => r.judge_agreement).map((r) => <div key={r.run} className="text-sm">{r.run}: judge agreed with me on <b>{(r.judge_agreement!.agreement * 100).toFixed(0)}%</b> of {r.judge_agreement!.n_graded} hand-graded summaries (κ = {r.judge_agreement!.cohen_kappa.toFixed(2)})</div>) : <p className="text-sm text-mute">Not measured yet: grade 30 summaries by hand (make judge-sheet).</p>}</div>
        </>
      )}
      <div className="card p-5"><h3 className="mb-3 text-[13px] font-semibold">SOP targets (goals, not results)</h3>
        {TARGETS.map(([k, v]) => <div key={k} className="flex justify-between border-b border-line/50 py-2 text-sm last:border-0"><span>{k}</span><span className="font-mono text-mute">{v}</span></div>)}
        <div className="mt-3"><Chip tone="neutral">unsafe action rate is proven by tests, not estimated</Chip></div></div>
    </div>
  );
}
