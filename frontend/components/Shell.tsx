"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { motion } from "framer-motion";
import { Activity, FlaskConical, Inbox, PhoneCall, ShieldCheck } from "lucide-react";
import { API, get, type RunStatus } from "@/lib/api";
import { Avatar } from "./ui";

function Health() {
  const [s, setS] = useState<"checking" | "ok" | "down">("checking");
  useEffect(() => {
    const check = () => fetch(`${API}/health`).then((r) => r.json()).then((j) => setS(j.status === "ok" ? "ok" : "down")).catch(() => setS("down"));
    check();
    const id = setInterval(check, 8000);
    return () => clearInterval(id);
  }, []);
  const c = s === "ok" ? "bg-green-500" : s === "down" ? "bg-red-500" : "bg-amber-400";
  return (
    <div className="flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1.5 text-xs text-mute">
      <span className={`h-2 w-2 rounded-full ${c} ${s === "ok" ? "ring-live" : ""}`} />
      API &amp; database <b className="font-semibold text-fg">{s === "ok" ? "operational" : s === "down" ? "unreachable" : "checking…"}</b>
    </div>
  );
}

function Nav() {
  const path = usePathname();
  const [pending, setPending] = useState(0);
  useEffect(() => {
    const poll = () => get<{ run_id: string; status: RunStatus; actions: unknown[] }[]>("/approvals/pending").then((r) => setPending(r.reduce((n, x) => n + x.actions.length, 0))).catch(() => setPending(0));
    poll();
    const id = setInterval(poll, 4000);
    return () => clearInterval(id);
  }, [path]);
  const items = [
    { href: "/", label: "Calls", icon: PhoneCall, badge: 0 },
    { href: "/queue", label: "Review queue", icon: Inbox, badge: pending },
    { href: "/results", label: "Evaluation", icon: FlaskConical, badge: 0 },
  ];
  return (
    <nav className="space-y-0.5">
      <div className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-wider text-mute/80">Workspace</div>
      {items.map((it) => {
        const active = it.href === "/" ? path === "/" || path.startsWith("/calls") || path.startsWith("/trace") : path.startsWith(it.href);
        return (
          <Link key={it.href} href={it.href} className={`relative flex items-center gap-3 rounded-lg px-3 py-2 text-[13.5px] font-medium transition ${active ? "text-brand" : "text-sub hover:bg-surface2"}`}>
            {active && <motion.span layoutId="nav" className="absolute inset-0 rounded-lg bg-brand-soft" />}
            <it.icon size={17} className="relative" /><span className="relative">{it.label}</span>
            {it.badge > 0 && <span className="relative ml-auto rounded-full bg-amber-500 px-1.5 text-[11px] font-bold text-white">{it.badge}</span>}
          </Link>
        );
      })}
    </nav>
  );
}

function Crumb() {
  const path = usePathname();
  const parts = path.split("/").filter(Boolean);
  const label = parts[0] === "calls" ? ["Calls", parts[1]] : parts[0] === "trace" ? ["Calls", "Run " + parts[1], "Trace"] : parts[0] === "queue" ? ["Review queue"] : parts[0] === "results" ? ["Evaluation"] : ["Calls"];
  return <div className="flex items-center gap-2 text-sm text-mute">{label.map((l, i) => <span key={i} className={i === label.length - 1 ? "font-semibold text-fg" : ""}>{i > 0 && <span className="mr-2">/</span>}{l}</span>)}</div>;
}

export default function Shell({ children }: { children: ReactNode }) {
  return (
    <>
      <div className="flex min-h-screen">
        <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col justify-between border-r border-line bg-surface p-4 md:flex">
          <div>
            <div className="mb-7 flex items-center gap-2.5 px-2 pt-1">
              <div className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-sm"><Activity size={19} strokeWidth={2.5} /></div>
              <div><div className="text-[17px] font-bold leading-none tracking-tight">CallSense</div><div className="mt-1 text-[11px] text-mute">ShopKart support</div></div>
            </div>
            <Nav />
          </div>
          <div className="rounded-xl border border-line bg-surface2 p-3 text-[11.5px] leading-snug text-mute">
            <div className="mb-1 flex items-center gap-1.5 font-semibold text-fg"><ShieldCheck size={14} className="text-ok" />Human in the loop</div>
            Writes run only after a recorded approval, and the tool server checks it again.
          </div>
        </aside>
        <main className="min-w-0 flex-1">
          <div className="flex items-center justify-center gap-2 border-b border-amber-200 bg-amber-50 px-4 py-1.5 text-xs text-amber-800">
            <span className="rounded bg-amber-500 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-white">Demo</span>
            Demo with synthetic data · no real customer data is used anywhere in this app.
          </div>
          <header className="sticky top-0 z-10 flex items-center justify-between border-b border-line bg-bg/85 px-6 py-3 backdrop-blur md:px-8">
            <Crumb />
            <div className="flex items-center gap-3"><Health /><div className="flex items-center gap-2"><Avatar name="Karan Devda" size={32} /><div className="hidden text-xs leading-tight sm:block"><div className="font-semibold">Karan Devda</div><div className="text-mute">Reviewer</div></div></div></div>
          </header>
          <div className="mx-auto max-w-[1360px] p-6 md:p-8">{children}</div>
        </main>
      </div>
    </>
  );
}
