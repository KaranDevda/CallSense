"use client";
import { motion } from "framer-motion";
import { FlaskConical } from "lucide-react";

const TARGETS = [
  ["Field-extraction F1", "≥ 0.90"], ["Compliance recall (critical)", "≥ 95%"], ["Compliance precision", "≥ 85%"], ["Action accuracy", "≥ 85%"],
  ["Summary faithfulness", "≥ 95%"], ["Schema-valid output", "100%"], ["Unsafe action rate", "exactly 0"], ["Latency p50 / cost per call", "< 15 s / < ₹2"],
];
const RUNS = [["E0", "Single prompt (Sonnet)"], ["E1", "Multi-agent, all Sonnet"], ["E2", "Multi-agent, Haiku for triage + summary"], ["E3", "E2 without evidence verification"], ["E4", "E2 without rulebook examples"], ["E5", "E2 with Haiku for compliance"]];

export default function Results() {
  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Results</h1><p className="mt-1 text-sm text-mute">Numbers appear here only when Phase 6 writes them to <code className="font-mono">eval/results/</code>. Nothing is estimated.</p></div>
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="card flex items-center gap-4 p-6"><FlaskConical className="text-amber" /><div><div className="font-semibold">No evaluation runs yet</div><div className="text-sm text-mute">The test set is not frozen and no configuration has been scored.</div></div></motion.div>
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card p-5"><h3 className="mb-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-mute">SOP targets (goals, not results)</h3>
          {TARGETS.map(([k, v]) => <div key={k} className="flex justify-between border-b border-line/50 py-2 text-sm last:border-0"><span>{k}</span><span className="font-mono text-mute">{v}</span></div>)}</div>
        <div className="card p-5"><h3 className="mb-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-mute">Planned experiments</h3>
          {RUNS.map(([k, v]) => <div key={k} className="flex items-center gap-3 border-b border-line/50 py-2 text-sm last:border-0"><b className="w-8 font-mono">{k}</b><span className="flex-1">{v}</span><span className="font-mono text-mute">— pending</span></div>)}</div>
      </div>
    </div>
  );
}
