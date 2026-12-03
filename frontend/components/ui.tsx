"use client";
import { useEffect, useState, type ReactNode } from "react";
import { motion } from "framer-motion";

export const TONE = {
  ok: "bg-ok-soft text-ok ring-ok/20",
  crit: "bg-crit-soft text-crit ring-crit/20",
  warn: "bg-warn-soft text-warn ring-warn/25",
  info: "bg-info-soft text-info ring-info/20",
  violet: "bg-violet-soft text-violet ring-violet/20",
  brand: "bg-brand-soft text-brand ring-brand/20",
  neutral: "bg-surface2 text-mute ring-line",
} as const;
export type Tone = keyof typeof TONE;

export const SEV: Record<string, { tone: Tone; mark: string; dot: string }> = {
  critical: { tone: "crit", mark: "bg-crit/15 decoration-crit", dot: "bg-crit" },
  high: { tone: "warn", mark: "bg-amber-300/40 decoration-amber-600", dot: "bg-amber-500" },
  medium: { tone: "info", mark: "bg-blue-200/60 decoration-blue-600", dot: "bg-blue-500" },
  low: { tone: "neutral", mark: "bg-slate-200/70 decoration-slate-500", dot: "bg-slate-400" },
};

export function Chip({ children, tone = "neutral", className = "" }: { children: ReactNode; tone?: Tone; className?: string }) {
  return <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-md px-2 py-0.5 text-[11.5px] font-medium ring-1 ring-inset ${TONE[tone]} ${className}`}>{children}</span>;
}

export function SevChip({ sev }: { sev: string }) {
  return <Chip tone={SEV[sev].tone} className="uppercase tracking-wide text-[10.5px] font-semibold">{sev}</Chip>;
}

export function Typewriter({ text, speed = 12 }: { text: string; speed?: number }) {
  const [n, setN] = useState(0);
  useEffect(() => {
    setN(0);
    const id = window.setInterval(() => setN((v) => (v >= text.length ? (clearInterval(id), v) : v + 2)), speed);
    return () => clearInterval(id);
  }, [text, speed]);
  return <span>{text.slice(0, n)}{n < text.length && <span className="blink text-brand">|</span>}</span>;
}

export function Skeleton({ lines = 3 }: { lines?: number }) {
  return <div className="space-y-2.5">{Array.from({ length: lines }).map((_, i) => <div key={i} className="shimmer h-3 rounded" style={{ width: `${96 - i * 17}%` }} />)}</div>;
}

export function Card({ title, right, children, delay = 0, pad = true }: { title: string; right?: ReactNode; children: ReactNode; delay?: number; pad?: boolean }) {
  return (
    <motion.section initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35, delay }} className="card">
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <h3 className="text-[13px] font-semibold text-fg">{title}</h3>{right}
      </div>
      <div className={pad ? "p-4" : ""}>{children}</div>
    </motion.section>
  );
}

const AV = [
  "bg-indigo-100 text-indigo-700", "bg-emerald-100 text-emerald-700", "bg-amber-100 text-amber-700",
  "bg-sky-100 text-sky-700", "bg-rose-100 text-rose-700", "bg-violet-100 text-violet-700",
];
export function Avatar({ name, size = 36 }: { name: string; size?: number }) {
  const h = [...name].reduce((a, c) => a + c.charCodeAt(0), 0);
  const ini = name.split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
  return <div style={{ width: size, height: size, fontSize: size * 0.36 }} className={`grid shrink-0 place-items-center rounded-full font-semibold ${AV[h % AV.length]}`}>{ini}</div>;
}

export const initials = (n: string) => n.split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
