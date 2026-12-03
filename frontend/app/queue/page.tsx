"use client";
import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import { Check, Inbox, X } from "lucide-react";
import { Avatar, Chip } from "@/components/ui";
import { CALLS } from "@/lib/demo";
import { useStore } from "@/lib/store";

export default function Queue() {
  const { runs, decide } = useStore();
  const items = CALLS.flatMap((c) => c.actions.filter((a) => runs[c.id].decisions[a.id]?.status === "pending").map((a) => ({ c, a })));
  return (
    <div className="space-y-6">
      <div><h1 className="text-[22px] font-bold tracking-tight">Review queue</h1><p className="mt-1 text-sm text-mute">Every proposed write waits here for a human. Nothing executes until approved.</p></div>
      {items.length === 0 ? (
        <div className="card grid place-items-center gap-3 p-16 text-center"><div className="grid h-14 w-14 place-items-center rounded-full bg-brand-soft text-brand"><Inbox size={26} /></div>
          <div className="text-base font-semibold">You&apos;re all caught up</div>
          <p className="max-w-sm text-sm text-mute">Open a call and press <b className="text-brand">Run agents</b>. When the graph pauses, its proposed actions land here.</p>
          <Link href="/calls/call_demo_01" className="mt-2 rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700">Run call_demo_01</Link></div>
      ) : (
        <div className="space-y-3">
          <AnimatePresence>
            {items.map(({ c, a }) => (
              <motion.div key={c.id + a.id} layout initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, x: 60 }} className="card flex flex-wrap items-center gap-4 p-4">
                <Avatar name={c.customer} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2"><code className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-xs font-medium">{a.tool}</code><Link href={`/calls/${c.id}`} className="text-xs text-mute hover:text-brand">{c.customer} · {c.id}</Link></div>
                  <div className="mt-1 text-sm text-sub">{a.reason}</div>
                  <div className="mt-0.5 text-xs text-brand">“{a.evidence}” · turn {a.evidenceTurn}</div>
                </div>
                <Chip tone="warn">pending</Chip>
                <div className="flex gap-2">
                  <button onClick={() => decide(c.id, a.id, { status: "approved" })} className="flex items-center gap-1 rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 active:scale-95"><Check size={13} />Approve</button>
                  <button onClick={() => decide(c.id, a.id, { status: "rejected" })} className="flex items-center gap-1 rounded-lg border border-red-200 bg-surface px-3 py-1.5 text-xs font-medium text-crit hover:bg-crit-soft active:scale-95"><X size={13} />Reject</button>
                </div>
              </motion.div>))}
          </AnimatePresence>
          <p className="text-xs text-mute">Approved actions run from the call page (&ldquo;Execute approved&rdquo;).</p>
        </div>
      )}
    </div>
  );
}
