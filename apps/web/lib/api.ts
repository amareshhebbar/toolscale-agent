export const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

export type StreamEvent = { event: string; data: any };

export function getToken(): string {
  if (typeof window === "undefined") return "";
  try {
    return localStorage.getItem("ts_token") || "";
  } catch {
    return "";
  }
}

export function setToken(token: string, guest = false) {
  try {
    if (token) {
      localStorage.setItem("ts_token", token);
      localStorage.setItem("ts_guest", guest ? "1" : "0");
    } else {
      localStorage.removeItem("ts_token");
      localStorage.removeItem("ts_guest");
    }
  } catch {}
}

export function isGuest(): boolean {
  if (typeof window === "undefined") return false;
  try {
    return localStorage.getItem("ts_guest") === "1";
  } catch {
    return false;
  }
}

export async function api<T = any>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json", ...(init.headers as Record<string, string>) };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const r = await fetch(`${API}${path}`, { ...init, headers });
  if (r.status === 401 && typeof window !== "undefined" && !path.startsWith("/auth")) {
    setToken("");
    window.location.href = "/login";
  }
  if (!r.ok) {
    let msg = r.statusText;
    try {
      const j = await r.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail || j);
    } catch {}
    throw new Error(msg);
  }
  return r.json();
}

export async function stream(path: string, body: unknown, onEvent: (e: StreamEvent) => void): Promise<void> {
  const r = await fetch(`${API}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${getToken()}` },
    body: JSON.stringify(body),
  });
  if (!r.ok || !r.body) {
    let msg = r.statusText;
    try {
      msg = (await r.json()).detail || msg;
    } catch {}
    throw new Error(msg);
  }
  const reader = r.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let idx;
    while ((idx = buf.indexOf("\n\n")) !== -1) {
      const block = buf.slice(0, idx);
      buf = buf.slice(idx + 2);
      const lines = block.split("\n");
      const ev = lines.find((l) => l.startsWith("event: "))?.slice(7) || "message";
      const data = lines.filter((l) => l.startsWith("data: ")).map((l) => l.slice(6)).join("\n");
      try {
        onEvent({ event: ev, data: JSON.parse(data) });
      } catch {
        onEvent({ event: ev, data });
      }
    }
  }
}
