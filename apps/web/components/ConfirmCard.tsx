"use client";

export default function ConfirmCard({ conf, onDecide, busy }: { conf: any; onDecide: (ok: boolean) => void; busy: boolean }) {
  return (
    <div className="max-w-2xl rounded-2xl border border-amber/50 bg-panel p-4">
      <div className="font-display text-[17px] font-semibold text-amber">Approve this action?</div>
      <p className="mt-0.5 text-[13px] text-muted">It moves money or cannot be undone, so it waits for you.</p>
      <div className="mt-3 space-y-3">
        {conf.actions.map((a: any) => (
          <div key={a.step_id} className="rounded-xl border border-line bg-ink/60 p-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-text">{a.summary}</span>
              <span className="rounded border border-amber/40 px-1.5 py-px text-[11px] text-amber">{a.side_effect}</span>
            </div>
            <div className="mt-1 overflow-x-auto whitespace-nowrap font-mono text-[12px] text-dim">
              {a.method} {a.path}
            </div>
            <pre className="mt-2 max-h-56 overflow-auto rounded-lg bg-ink p-2.5 font-mono text-[12px] leading-relaxed text-muted">{JSON.stringify(a.args, null, 2)}</pre>
          </div>
        ))}
      </div>
      <div className="mt-4 flex gap-2">
        <button disabled={busy} onClick={() => onDecide(true)} className="rounded-lg bg-amber px-4 py-2 text-[14px] font-semibold text-ink hover:brightness-110 disabled:opacity-50">
          Approve
        </button>
        <button disabled={busy} onClick={() => onDecide(false)} className="rounded-lg border border-line px-4 py-2 text-[14px] text-text hover:bg-raised disabled:opacity-50">
          Reject
        </button>
      </div>
    </div>
  );
}
