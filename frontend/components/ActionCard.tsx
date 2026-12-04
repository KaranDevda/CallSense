"use client";
import { Fragment, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, Pencil, Quote, X } from "lucide-react";
import { Chip } from "./ui";
import { WRITE_TOOLS } from "@/lib/steps";
import { str, type Action } from "@/lib/api";

export type Local = { status: "pending" | "approved" | "rejected"; edited?: boolean; args?: Record<string, string> };

export default function ActionCard({ a, d, onDecide, onFocus, locked }: { a: Action; d: Local; onDecide: (d: Local) => void; onFocus: () => void; locked: boolean }) {
  const [editing, setEditing] = useState(false);
  const original = Object.fromEntries(Object.entries(a.args).map(([k, v]) => [k, str(v)]));
  const [args, setArgs] = useState<Record<string, string>>(original);
  const tone = d.status === "approved" ? "border-green-300 bg-ok-soft/50" : d.status === "rejected" ? "border-red-200 bg-crit-soft/40 opacity-70" : "border-line bg-surface";
  return (
    <motion.div layout initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className={`rounded-xl border p-3.5 shadow-sm transition-colors ${tone}`}>
      <div className="flex flex-wrap items-center gap-2">
        <code className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[12px] font-medium text-slate-800">{a.tool}</code>
        {WRITE_TOOLS.has(a.tool) && <Chip tone="warn">write · needs approval</Chip>}
        {d.edited && <Chip tone="violet">edited</Chip>}
        {d.status !== "pending" && <Chip tone={d.status === "approved" ? "ok" : "crit"}>{d.status}</Chip>}
      </div>
      <p className="mt-2 text-[13px] text-sub">{a.reason}</p>
      {editing ? (
        <div className="mt-2.5 space-y-1.5">
          {Object.entries(args).map(([k, v]) => (
            <label key={k} className="flex items-center gap-2 text-xs"><span className="w-20 shrink-0 font-mono text-mute">{k}</span>
              <input value={v} onChange={(e) => setArgs({ ...args, [k]: e.target.value })} className="w-full rounded-md border border-line bg-surface px-2 py-1.5 text-fg outline-none focus:border-brand focus:ring-2 focus:ring-brand/15" /></label>
          ))}
          <div className="flex gap-2 pt-1">
            <button onClick={() => { onDecide({ status: "approved", edited: true, args }); setEditing(false); }} className="rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-white">Save &amp; approve</button>
            <button onClick={() => { setArgs(original); setEditing(false); }} className="rounded-lg border border-line px-3 py-1.5 text-xs text-mute">Cancel</button>
          </div>
        </div>
      ) : (
        <dl className="mt-2.5 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 rounded-lg bg-surface2 px-3 py-2 font-mono text-[11.5px]">
          {Object.entries(d.args ?? original).map(([k, v]) => (<Fragment key={k}><dt className="text-mute">{k}</dt><dd className="break-all text-fg">{v}</dd></Fragment>))}
        </dl>
      )}
      <button onClick={onFocus} className="mt-2.5 flex items-start gap-1.5 text-left text-[12px] text-brand hover:underline"><Quote size={12} className="mt-0.5 shrink-0" />“{a.evidence_quote}” <span className="text-mute">· turn {a.turn_index}</span></button>
      <AnimatePresence>
        {!locked && !editing && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="mt-3 flex gap-2">
            <button onClick={() => onDecide({ status: "approved", args: d.args })} className="flex items-center gap-1 rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-indigo-700 active:scale-95"><Check size={13} />Approve</button>
            <button onClick={() => setEditing(true)} className="flex items-center gap-1 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-medium text-sub transition hover:bg-surface2 active:scale-95"><Pencil size={12} />Edit</button>
            <button onClick={() => onDecide({ status: "rejected" })} className="flex items-center gap-1 rounded-lg border border-red-200 bg-surface px-3 py-1.5 text-xs font-medium text-crit transition hover:bg-crit-soft active:scale-95"><X size={13} />Reject</button>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}
