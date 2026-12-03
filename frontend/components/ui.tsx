"use client";
import { useEffect, useState, type ReactNode } from "react";
import { motion } from "framer-motion";

export const SEV: Record<string, { text: string; bg: string; ring: string; mark: string }> = {
  critical: { text: "text-rose", bg: "bg-rose/15", ring: "ring-rose/40", mark: "bg-rose/30 decoration-rose" },
  high: { text: "text-amber", bg: "bg-amber/15", ring: "ring-amber/40", mark: "bg-amber/25 decoration-amber" },
  medium: { text: "text-sky", bg: "bg-sky/15", ring: "ring-sky/40", mark: "bg-sky/25 decoration-sky" },
  low: { text: "text-mute", bg: "bg-white/5", ring: "ring-white/15", mark: "bg-white/15 decoration-mute" },
};

export function Chip({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium ring-1 ring-inset ${className}`}>{children}</span>;
}

export function SevChip({ sev }: { sev: string }) {
  const s = SEV[sev];
  return <Chip className={`${s.text} ${s.bg} ${s.ring} uppercase tracking-wide`}>{sev}</Chip>;
}

export function Typewriter({ text, speed = 14 }: { text: string; speed?: number }) {
  const [n, setN] = useState(0);
  useEffect(() => {
    setN(0);
    const id = window.setInterval(() => setN((v) => (v >= text.length ? (clearInterval(id), v) : v + 2)), speed);
    return () => clearInterval(id);
  }, [text, speed]);
  return <span>{text.slice(0, n)}{n < text.length && <span className="blink text-teal">▍</span>}</span>;
}

export function Skeleton({ lines = 3 }: { lines?: number }) {
  return <div className="space-y-2">{Array.from({ length: lines }).map((_, i) => <div key={i} className="shimmer h-3 rounded" style={{ width: `${95 - i * 18}%` }} />)}</div>;
}

export function Card({ title, right, children, delay = 0 }: { title: string; right?: ReactNode; children: ReactNode; delay?: number }) {
  return (
    <motion.section initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4, delay }} className="card p-4">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-mute">{title}</h3>{right}
      </div>
      {children}
    </motion.section>
  );
}

export const initials = (n: string) => n.split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
