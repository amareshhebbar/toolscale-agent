"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api, getToken, isGuest, setToken } from "@/lib/api";
import { CODE, REPO, code } from "@/lib/repo";
import Logo from "@/components/Logo";

function ToolCount({ total }: { total: number }) {
  const [open, setOpen] = useState(false);
  const [src, setSrc] = useState<any>(null);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (open && !src) api("/tools/sources").then(setSrc).catch(() => {});
    const close = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open, src]);
  return (
    <div ref={box} className="relative">
      <button onClick={() => setOpen(!open)} title="Where do these tools come from?" className={`rounded-md border px-2 py-1 text-[12px] hover:border-peri ${open ? "border-peri text-text" : "border-line text-muted"}`}>
        <b className="font-semibold text-text">{total.toLocaleString()}</b> tools
      </button>
      {open && (
        <div className="absolute right-0 top-9 z-30 w-[380px] rounded-xl border border-line bg-panel p-4 shadow-2xl shadow-black/40">
          <div className="font-display text-[15px] font-semibold">Where the {total.toLocaleString()} tools come from</div>
          <p className="mt-1 text-[12.5px] leading-relaxed text-muted">Each tool is one API operation, generated from a spec file. None is hand written.</p>
          <div className="mt-3 space-y-1.5">
            {(src?.sources || []).map((s: any) => (
              <div key={s.key} className="flex items-center justify-between gap-3 text-[13px]">
                <a href={s.code ? code(s.code) : REPO} target="_blank" rel="noreferrer" className="min-w-0 truncate text-text hover:text-peri">
                  {s.label}
                </a>
                <span className={`shrink-0 tabular-nums ${s.origin === "given" ? "text-mint" : "text-muted"}`}>{s.tools.toLocaleString()}</span>
              </div>
            ))}
            {src && (
              <div className="flex justify-between border-t border-line pt-1.5 text-[13px] font-semibold">
                <span>Total</span>
                <span className="tabular-nums">{src.total.toLocaleString()}</span>
              </div>
            )}
          </div>
          <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[12.5px]">
            <Link href="/tools/#sources" onClick={() => setOpen(false)} className="text-peri hover:underline">Browse all tools</Link>
            <a href={CODE.registry} target="_blank" rel="noreferrer" className="text-peri hover:underline">Code that builds them</a>
            <a href={CODE.sources} target="_blank" rel="noreferrer" className="text-peri hover:underline">Source list</a>
          </div>
        </div>
      )}
    </div>
  );
}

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
  const services = health ? health.services.filter((s: string) => s !== "internal") : [];
  return (
    <header className="flex h-14 shrink-0 items-center gap-6 border-b border-line bg-ink px-5">
      <Link href="/" className="flex items-center gap-2.5">
        <Logo />
        <span className="font-display text-[17px] font-semibold tracking-tight">ToolScale</span>
      </Link>
      <nav className="flex gap-1">
        {links.map(([href, label]) => (
          <Link key={href} href={href} className={`rounded-md px-3 py-1.5 text-[14px] ${active(href) ? "bg-raised text-text" : "text-muted hover:text-text"}`}>
            {label}
          </Link>
        ))}
        <a href={REPO} target="_blank" rel="noreferrer" className="rounded-md px-3 py-1.5 text-[14px] text-muted hover:text-text">
          GitHub
        </a>
      </nav>
      <div className="ml-auto flex items-center gap-3">
        {health && (
          <div className="hidden items-center gap-2 md:flex">
            <ToolCount total={health.tools} />
            <a href={CODE.sources} target="_blank" rel="noreferrer" title={`Services: ${services.join(", ")}. Click to see the source list on GitHub.`} className="rounded-md border border-line px-2 py-1 text-[12px] text-muted hover:border-peri">
              <b className="font-semibold text-text">{services.length}</b> services
            </a>
            <a
              href={CODE.paypalAuth}
              target="_blank"
              rel="noreferrer"
              title={health.paypal_mode === "sandbox" ? "PayPal calls go to api-m.sandbox.paypal.com with OAuth. Click to see the code." : "PayPal calls go to the built in mock. Click to see the code."}
              className={`rounded-md border px-2 py-1 text-[12px] hover:border-peri ${health.paypal_mode === "sandbox" ? "border-mint/40 text-mint" : "border-line text-muted"}`}
            >
              PayPal {health.paypal_mode}
            </a>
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
