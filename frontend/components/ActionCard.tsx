"use client";
import { Fragment, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, Pencil, Quote, X } from "lucide-react";
import { Chip } from "./ui";
import { WRITE_TOOLS, type Action } from "@/lib/demo";
import type { Decision } from "@/lib/store";

export default function ActionCard({ a, d, onDecide, onFocus, locked }: { a: Action; d: Decision; onDecide: (d: Decision) => void; onFocus: () => void; locked: boolean }) {
  const [editing, setEditing] = useState(false);
  const [args, setArgs] = useState(a.args);
  const tone = d.status === "approved" ? "border-teal/60 bg-teal/5" : d.status === "rejected" ? "border-rose/40 bg-rose/5 opacity-60" : "border-line bg-panel/60";
  return (
    <motion.div layout initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className={`rounded-xl border p-3.5 transition-colors ${tone}`}>
      <div className="flex flex-wrap items-center gap-2">
        <code className="rounded bg-ink px-2 py-0.5 font-mono text-[12px] text-teal">{a.tool}</code>
        {WRITE_TOOLS.has(a.tool) && <Chip className="bg-amber/10 text-amber ring-amber/30">write · needs approval</Chip>}
        {d.edited && <Chip className="bg-violet/10 text-violet ring-violet/30">edited</Chip>}
        {d.status !== "pending" && <Chip className={d.status === "approved" ? "bg-teal/10 text-teal ring-teal/30" : "bg-rose/10 text-rose ring-rose/30"}>{d.status}</Chip>}
      </div>
      <p className="mt-2 text-[13px] text-white/90">{a.reason}</p>
      {editing ? (
        <div className="mt-2 space-y-1.5">
          {Object.entries(args).map(([k, v]) => (
            <label key={k} className="flex items-center gap-2 text-xs"><span className="w-20 shrink-0 font-mono text-mute">{k}</span>
              <input value={v} onChange={(e) => setArgs({ ...args, [k]: e.target.value })} className="w-full rounded-md border border-line bg-ink px-2 py-1 text-white outline-none focus:border-teal" /></label>
          ))}
          <div className="flex gap-2 pt-1">
            <button onClick={() => { onDecide({ status: "approved", edited: true, args }); setEditing(false); }} className="rounded-lg bg-teal px-3 py-1 text-xs font-semibold text-ink">Save & approve</button>
            <button onClick={() => { setArgs(a.args); setEditing(false); }} className="rounded-lg border border-line px-3 py-1 text-xs text-mute">Cancel</button>
          </div>
        </div>
      ) : (
        <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 font-mono text-[11.5px]">
          {Object.entries(d.args ?? a.args).map(([k, v]) => (<Fragment key={k}><dt className="text-mute">{k}</dt><dd className="text-white/90">{v}</dd></Fragment>))}
        </dl>
      )}
      <button onClick={onFocus} className="mt-2.5 flex items-start gap-1.5 text-left text-[11.5px] text-sky hover:underline"><Quote size={12} className="mt-0.5 shrink-0" />“{a.evidence}” <span className="text-mute">· turn {a.evidenceTurn}</span></button>
      <AnimatePresence>
        {!locked && !editing && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="mt-3 flex gap-2">
            <button onClick={() => onDecide({ status: "approved", args: d.args })} className="flex items-center gap-1 rounded-lg bg-teal px-3 py-1.5 text-xs font-semibold text-ink transition hover:brightness-110 active:scale-95"><Check size={13} />Approve</button>
            <button onClick={() => setEditing(true)} className="flex items-center gap-1 rounded-lg border border-line px-3 py-1.5 text-xs text-white transition hover:bg-white/5 active:scale-95"><Pencil size={12} />Edit</button>
            <button onClick={() => onDecide({ status: "rejected" })} className="flex items-center gap-1 rounded-lg border border-rose/40 px-3 py-1.5 text-xs text-rose transition hover:bg-rose/10 active:scale-95"><X size={13} />Reject</button>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}
