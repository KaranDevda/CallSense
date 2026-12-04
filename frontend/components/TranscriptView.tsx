"use client";
import { useEffect, useRef, type ReactNode } from "react";
import { motion } from "framer-motion";
import { Avatar, SEV } from "./ui";
import type { Turn } from "@/lib/api";

export type Focus = { turn: number; quote: string } | null;
export type Mark = { turn: number; quote: string; severity?: string };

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
    out.push(<mark key={n} className={`rounded-sm px-0.5 text-fg underline decoration-2 underline-offset-[3px] ${h.cls} ${h.active ? "flash-quote" : ""}`}>{text.slice(h.start, h.end)}</mark>);
    pos = h.end;
  });
  out.push(text.slice(pos));
  return out;
}

/** Transcript with evidence highlighting: flag quotes (by severity) and action evidence (dotted). */
export default function TranscriptView({ turns, flags, evidence, focus }: { turns: Turn[]; flags: Mark[]; evidence: Mark[]; focus: Focus }) {
  const refs = useRef<(HTMLDivElement | null)[]>([]);
  useEffect(() => { if (focus) refs.current[focus.turn]?.scrollIntoView({ behavior: "smooth", block: "center" }); }, [focus]);
  return (
    <div className="card flex max-h-[700px] flex-col overflow-hidden">
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <h3 className="text-[13px] font-semibold">Transcript <span className="font-normal text-mute">(PII masked)</span></h3>
        <span className="text-[11.5px] text-mute">{turns.length} turns</span>
      </div>
      <div className="space-y-4 overflow-y-auto bg-surface2 p-4">
        {turns.map((t, i) => {
          const marks = [
            ...flags.filter((f) => f.turn === i).map((f) => ({ quote: f.quote, cls: SEV[f.severity ?? "low"].mark, active: focus?.turn === i && focus.quote === f.quote })),
            ...evidence.filter((a) => a.turn === i).map((a) => ({ quote: a.quote, cls: "decoration-dotted decoration-brand bg-brand/10", active: focus?.turn === i && focus.quote === a.quote })),
          ];
          const agent = t.speaker === "agent";
          return (
            <motion.div key={i} ref={(el) => { refs.current[i] = el; }} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: Math.min(i * 0.05, 0.5) }}
              className={`flex items-end gap-2.5 ${agent ? "" : "flex-row-reverse"}`}>
              <Avatar name={agent ? "Agent A" : "Customer C"} size={28} />
              <div className={`max-w-[82%] rounded-2xl px-3.5 py-2.5 text-[13.5px] leading-relaxed shadow-sm ${agent ? "rounded-bl-md border border-line bg-surface" : "rounded-br-md bg-brand-soft"} ${focus?.turn === i ? "ring-2 ring-brand/30" : ""}`}>
                <div className="mb-0.5 flex items-center gap-2 text-[10.5px] font-medium text-mute">{agent ? "Agent" : "Customer"}<span className="font-mono opacity-70">#{i}</span></div>
                {renderTurn(t.text, marks)}
              </div>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
