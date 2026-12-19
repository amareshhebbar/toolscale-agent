"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api, getToken, isGuest, setToken } from "@/lib/api";

export default function Nav() {
  const path = usePathname();
  const [email, setEmail] = useState("");
  const [health, setHealth] = useState<any>(null);
  useEffect(() => {
    api("/health").then(setHealth).catch(() => setHealth(null));
    if (getToken()) api("/auth/me").then((m) => setEmail(m.guest || isGuest() ? "Guest (not saved)" : m.email)).catch(() => {});
  }, [path]);
  const links = [
    ["/", "Chat"],
    ["/tools", "Tools"],
    ["/eval", "Eval"],
  ];
  return (
    <header className="nav">
      <div className="brand">ToolScale</div>
      <nav>
        {links.map(([href, label]) => (
          <Link key={href} href={href} className={path === href ? "active" : ""}>
            {label}
          </Link>
        ))}
      </nav>
      <div className="nav-right">
        {health && (
          <span className="pill" title={`embedder ${health.embedder}, reranker ${health.reranker}, store ${health.vector_store}`}>
            {health.tools.toLocaleString()} tools · {health.services.length - 1} services · PayPal {health.paypal_mode}
          </span>
        )}
        {email ? (
          <button
            className="link"
            onClick={() => {
              setToken("");
              window.location.href = "/login";
            }}
          >
            {email} · {email.startsWith("Guest") ? "Exit" : "Log out"}
          </button>
        ) : (
          path !== "/login" && <Link href="/login">Log in</Link>
        )}
      </div>
    </header>
  );
}
