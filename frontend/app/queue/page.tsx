"use client";
import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import { Check, Inbox, X } from "lucide-react";
import { Chip } from "@/components/ui";
import { CALLS } from "@/lib/demo";
import { useStore } from "@/lib/store";

export default function Queue() {
  const { runs, decide } = useStore();
  const items = CALLS.flatMap((c) => c.actions.filter((a) => runs[c.id].decisions[a.id]?.status === "pending" ).map((a) => ({ c, a })));
  return (
    <div>
      <div className="mb-6"><h1 className="text-2xl font-bold">Review queue</h1><p className="mt-1 text-sm text-mute">Every proposed write waits here for a human. Nothing executes until approved.</p></div>
      {items.length === 0 ? (
        <div className="card grid place-items-center gap-3 p-16 text-center"><Inbox size={36} className="text-mute" /><div className="font-semibold">Queue is empty</div>
          <p className="max-w-sm text-sm text-mute">Open a call and press <b className="text-teal">Run agents</b>. When the graph pauses, its proposed actions appear here.</p>
          <Link href="/calls/call_demo_01" className="mt-2 rounded-xl bg-teal px-4 py-2 text-sm font-bold text-ink">Run call_demo_01</Link></div>
      ) : (
        <div className="space-y-3">
          <AnimatePresence>
            {items.map(({ c, a }) => (
              <motion.div key={c.id + a.id} layout initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, x: 60 }} className="card flex flex-wrap items-center gap-4 p-4">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2"><code className="rounded bg-ink px-2 py-0.5 font-mono text-xs text-teal">{a.tool}</code><Link href={`/calls/${c.id}`} className="text-xs text-mute hover:text-white">{c.id}</Link></div>
                  <div className="mt-1 text-sm">{a.reason}</div>
                  <div className="mt-1 text-xs text-sky">“{a.evidence}” · turn {a.evidenceTurn}</div>
                </div>
                <Chip className="bg-amber/10 text-amber ring-amber/30">pending</Chip>
                <div className="flex gap-2">
                  <button onClick={() => decide(c.id, a.id, { status: "approved" })} className="flex items-center gap-1 rounded-lg bg-teal px-3 py-1.5 text-xs font-semibold text-ink active:scale-95"><Check size={13} />Approve</button>
                  <button onClick={() => decide(c.id, a.id, { status: "rejected" })} className="flex items-center gap-1 rounded-lg border border-rose/40 px-3 py-1.5 text-xs text-rose active:scale-95"><X size={13} />Reject</button>
                </div>
              </motion.div>))}
          </AnimatePresence>
          <p className="text-xs text-mute">Approved actions run from the call page (&ldquo;Execute approved&rdquo;).</p>
        </div>
      )}
    </div>
  );
}
