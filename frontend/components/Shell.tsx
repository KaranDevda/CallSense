"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { motion } from "framer-motion";
import { Activity, Database, FlaskConical, Inbox, PhoneCall, ShieldCheck } from "lucide-react";
import { Provider, useStore } from "@/lib/store";

function Health() {
  const [s, setS] = useState<"checking" | "ok" | "down">("checking");
  useEffect(() => {
    const check = () => fetch("http://localhost:8000/health").then((r) => r.json()).then((j) => setS(j.status === "ok" ? "ok" : "down")).catch(() => setS("down"));
    check();
    const id = setInterval(check, 8000);
    return () => clearInterval(id);
  }, []);
  const c = s === "ok" ? "bg-teal" : s === "down" ? "bg-rose" : "bg-amber";
  return (
    <div className="flex items-center gap-2 rounded-lg border border-line bg-panel/70 px-3 py-2 text-xs text-mute">
      <span className={`h-2 w-2 rounded-full ${c} ${s === "ok" ? "pulse-teal" : ""}`} />
      <Database size={13} /> API + DB: <b className="text-white">{s === "ok" ? "healthy" : s === "down" ? "unreachable" : "checking"}</b>
    </div>
  );
}

function Nav() {
  const path = usePathname();
  const { runs } = useStore();
  const pending = Object.values(runs).reduce((n, r) => n + Object.values(r.decisions).filter((d) => d.status === "pending").length, 0);
  const items = [
    { href: "/", label: "Calls", icon: PhoneCall, badge: 0 },
    { href: "/queue", label: "Review queue", icon: Inbox, badge: pending },
    { href: "/results", label: "Results", icon: FlaskConical, badge: 0 },
  ];
  return (
    <nav className="space-y-1">
      {items.map((it) => {
        const active = it.href === "/" ? path === "/" || path.startsWith("/calls") || path.startsWith("/trace") : path.startsWith(it.href);
        return (
          <Link key={it.href} href={it.href} className={`relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition ${active ? "text-white" : "text-mute hover:text-white"}`}>
            {active && <motion.span layoutId="nav" className="absolute inset-0 rounded-xl bg-panel2 ring-1 ring-line" />}
            <it.icon size={17} className="relative" /><span className="relative">{it.label}</span>
            {it.badge > 0 && <span className="relative ml-auto rounded-full bg-amber px-2 text-[11px] font-bold text-ink">{it.badge}</span>}
          </Link>
        );
      })}
    </nav>
  );
}

export default function Shell({ children }: { children: ReactNode }) {
  return (
    <Provider>
      <div className="flex min-h-screen">
        <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col justify-between border-r border-line bg-ink/60 p-5 backdrop-blur md:flex">
          <div>
            <div className="mb-8 flex items-center gap-3">
              <div className="grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br from-teal to-sky text-ink"><Activity size={20} strokeWidth={2.6} /></div>
              <div><div className="text-lg font-bold leading-none">CallSense</div><div className="mt-1 text-[11px] text-mute">Post-call intelligence</div></div>
            </div>
            <Nav />
          </div>
          <div className="space-y-3">
            <Health />
            <div className="flex items-start gap-2 text-[11px] leading-snug text-mute"><ShieldCheck size={14} className="mt-0.5 shrink-0 text-teal" />Writes run only after a recorded human approval, checked again inside the tool server.</div>
          </div>
        </aside>
        <main className="min-w-0 flex-1">
          <div className="flex items-center justify-center gap-2 border-b border-amber/30 bg-amber/10 px-4 py-2 text-xs text-amber">
            <span className="rounded bg-amber px-1.5 py-0.5 text-[10px] font-bold uppercase text-ink">Demo with synthetic data</span>
            Pipeline below is a scripted preview. Real agent runs arrive in Phases 4–7; no metrics are shown.
          </div>
          <div className="mx-auto max-w-[1400px] p-5 md:p-8">{children}</div>
        </main>
      </div>
    </Provider>
  );
}
