"use client";
import Link from "next/link";
import { motion } from "framer-motion";
import { ChevronRight, ShieldAlert } from "lucide-react";
import { Chip, SevChip, initials } from "@/components/ui";
import { CALLS } from "@/lib/demo";
import { useStore } from "@/lib/store";

const STATUS = {
  idle: ["Not run", "bg-white/5 text-mute ring-white/15"], running: ["Agents running", "bg-teal/10 text-teal ring-teal/30"],
  paused: ["Awaiting approval", "bg-amber/10 text-amber ring-amber/30 pulse-amber"], executing: ["Executing", "bg-teal/10 text-teal ring-teal/30"],
  done: ["Completed", "bg-teal/10 text-teal ring-teal/30"],
} as const;

export default function Calls() {
  const { runs } = useStore();
  return (
    <div>
      <div className="mb-6"><h1 className="text-2xl font-bold">Calls</h1><p className="mt-1 text-sm text-mute">Five synthetic ShopKart support calls. Open one and run the agents.</p></div>
      <div className="card overflow-hidden">
        <div className="grid grid-cols-[2.2fr_1.2fr_1fr_.8fr_1.2fr_24px] gap-3 border-b border-line px-5 py-3 text-[11px] font-semibold uppercase tracking-[0.12em] text-mute">
          <div>Call</div><div>Intent</div><div>Sentiment</div><div>Flags</div><div>Status</div><div />
        </div>
        {CALLS.map((c, i) => {
          const r = runs[c.id], [label, cls] = STATUS[r.phase];
          const top = c.flags.length ? c.flags.reduce((a, b) => (["critical", "high", "medium", "low"].indexOf(a.severity) <= ["critical", "high", "medium", "low"].indexOf(b.severity) ? a : b)).severity : null;
          return (
            <motion.div key={c.id} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.06 }}>
              <Link href={`/calls/${c.id}`} className="grid grid-cols-[2.2fr_1.2fr_1fr_.8fr_1.2fr_24px] items-center gap-3 border-b border-line/60 px-5 py-4 transition last:border-0 hover:bg-white/[0.04]">
                <div className="flex items-center gap-3">
                  <div className="grid h-9 w-9 place-items-center rounded-full bg-gradient-to-br from-violet/40 to-sky/40 text-xs font-bold">{initials(c.customer)}</div>
                  <div><div className="font-semibold">{c.id}</div><div className="text-xs text-mute">{c.customer} · {c.language} · {c.duration}</div></div>
                </div>
                <div className="text-sm capitalize">{c.intent.replace(/_/g, " ")}</div>
                <div className="text-sm text-mute capitalize">{c.sentiment[0]} → {c.sentiment[1]}</div>
                <div>{r.steps.compliance === "done" || r.phase === "done" ? (top ? <span className="flex items-center gap-1.5"><ShieldAlert size={14} className="text-mute" />{c.flags.length} <SevChip sev={top} /></span> : <span className="text-sm text-teal">clean</span>) : <span className="text-sm text-mute">—</span>}</div>
                <div><Chip className={cls}>{label}</Chip></div>
                <ChevronRight size={16} className="text-mute" />
              </Link>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
