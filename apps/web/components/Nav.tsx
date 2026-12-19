"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api, getToken, isGuest, setToken } from "@/lib/api";

export default function Nav() {
  const path = usePathname();
  const [who, setWho] = useState("");
  const [health, setHealth] = useState<any>(null);
  useEffect(() => {
    api("/health").then(setHealth).catch(() => setHealth(null));
    if (getToken()) api("/auth/me").then((m) => setWho(m.guest || isGuest() ? "Guest" : m.email)).catch(() => {});
  }, [path]);
  const links = [
    ["/", "Chat"],
    ["/tools/", "Tools"],
    ["/eval/", "Benchmark"],
  ];
  const active = (href: string) => (href === "/" ? path === "/" : path.startsWith(href.replace(/\/$/, "")));
  return (
    <header className="flex h-14 shrink-0 items-center gap-6 border-b border-line bg-ink px-5">
      <Link href="/" className="flex items-center gap-2">
        <span className="grid h-7 w-7 place-items-center rounded-lg bg-peri font-display text-[15px] font-bold text-ink">T</span>
        <span className="font-display text-[17px] font-semibold tracking-tight">ToolScale</span>
      </Link>
      <nav className="flex gap-1">
        {links.map(([href, label]) => (
          <Link key={href} href={href} className={`rounded-md px-3 py-1.5 text-[14px] ${active(href) ? "bg-raised text-text" : "text-muted hover:text-text"}`}>
            {label}
          </Link>
        ))}
      </nav>
      <div className="ml-auto flex items-center gap-3">
        {health && (
          <div className="hidden items-center gap-2 md:flex" title={`Embedder ${health.embedder}, reranker ${health.reranker}, vector store ${health.vector_store}`}>
            <span className="rounded-md border border-line px-2 py-1 text-[12px] text-muted">
              <b className="font-semibold text-text">{health.tools.toLocaleString()}</b> tools
            </span>
            <span className="rounded-md border border-line px-2 py-1 text-[12px] text-muted">
              <b className="font-semibold text-text">{health.services.filter((s: string) => s !== "internal").length}</b> services
            </span>
            <span className={`rounded-md border px-2 py-1 text-[12px] ${health.paypal_mode === "sandbox" ? "border-mint/40 text-mint" : "border-line text-muted"}`}>
              PayPal {health.paypal_mode}
            </span>
          </div>
        )}
        {who ? (
          <button
            className="rounded-md px-2 py-1 text-[13px] text-muted hover:bg-raised hover:text-text"
            onClick={() => {
              setToken("");
              window.location.href = "/login/";
            }}
            title={who === "Guest" ? "Leave guest mode" : "Log out"}
          >
            {who === "Guest" ? "Guest, not saved" : who}
            <span className="ml-2 text-peri">{who === "Guest" ? "Exit" : "Log out"}</span>
          </button>
        ) : (
          !path.startsWith("/login") && (
            <Link href="/login/" className="rounded-md bg-peri px-3 py-1.5 text-[13px] font-semibold text-ink">
              Start
            </Link>
          )
        )}
      </div>
    </header>
  );
}
