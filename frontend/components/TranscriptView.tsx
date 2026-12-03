"use client";
import { useEffect, useRef, type ReactNode } from "react";
import { motion } from "framer-motion";
import { SEV } from "./ui";
import type { Call } from "@/lib/demo";

export type Focus = { turn: number; quote: string } | null;

function renderTurn(text: string, marks: { quote: string; cls: string; active: boolean }[]): ReactNode {
  type Hit = { start: number; end: number; cls: string; active: boolean };
  const hits: Hit[] = [];
  for (const m of marks) {
    const i = text.toLowerCase().indexOf(m.quote.toLowerCase());
    if (i >= 0) hits.push({ start: i, end: i + m.quote.length, cls: m.cls, active: m.active });
  }
  hits.sort((a, b) => a.start - b.start);
  const out: ReactNode[] = []; let pos = 0;
  hits.forEach((h, n) => {
    if (h.start < pos) return;
    out.push(text.slice(pos, h.start));
    out.push(<mark key={n} className={`rounded px-0.5 text-white underline decoration-2 underline-offset-4 ${h.cls} ${h.active ? "flash-quote" : ""}`}>{text.slice(h.start, h.end)}</mark>);
    pos = h.end;
  });
  out.push(text.slice(pos));
  return out;
}

export default function TranscriptView({ call, showFlags, showEvidence, focus }: { call: Call; showFlags: boolean; showEvidence: boolean; focus: Focus }) {
  const refs = useRef<(HTMLDivElement | null)[]>([]);
  useEffect(() => { if (focus) refs.current[focus.turn]?.scrollIntoView({ behavior: "smooth", block: "center" }); }, [focus]);
  return (
    <div className="card flex max-h-[680px] flex-col overflow-hidden">
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <h3 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-mute">Transcript</h3>
        <span className="text-[11px] text-mute">{call.turns.length} turns · {call.duration}</span>
      </div>
      <div className="space-y-3 overflow-y-auto p-4">
        {call.turns.map((t, i) => {
          const marks = [
            ...(showFlags ? call.flags.filter((f) => f.turn === i).map((f) => ({ quote: f.quote, cls: SEV[f.severity].mark, active: focus?.turn === i && focus.quote === f.quote })) : []),
            ...(showEvidence ? call.actions.filter((a) => a.evidenceTurn === i).map((a) => ({ quote: a.evidence, cls: "bg-sky/10 decoration-sky/70 decoration-dotted", active: focus?.turn === i && focus.quote === a.evidence })) : []),
          ];
          const agent = t.speaker === "agent";
          return (
            <motion.div key={i} ref={(el) => { refs.current[i] = el; }} initial={{ opacity: 0, x: agent ? -10 : 10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: Math.min(i * 0.05, 0.5) }}
              className={`flex gap-3 ${agent ? "" : "flex-row-reverse"}`}>
              <div className={`mt-1 grid h-7 w-7 shrink-0 place-items-center rounded-full text-[10px] font-bold ${agent ? "bg-teal/20 text-teal" : "bg-violet/20 text-violet"}`}>{agent ? "AG" : "CU"}</div>
              <div className={`max-w-[85%] rounded-2xl px-3.5 py-2 text-[13.5px] leading-relaxed ${agent ? "rounded-tl-sm bg-panel2" : "rounded-tr-sm bg-violet/10"} ${focus?.turn === i ? "ring-1 ring-white/30" : ""}`}>
                <div className="mb-0.5 flex items-center gap-2 text-[10px] uppercase tracking-wider text-mute">{agent ? call.agent : call.customer}<span className="font-mono">[{i}]</span></div>
                {renderTurn(t.text, marks)}
              </div>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
