"use client";

export default function ConfirmCard({ conf, onDecide, busy }: { conf: any; onDecide: (ok: boolean) => void; busy: boolean }) {
  return (
    <div className="confirm">
      <div className="confirm-title">Approval needed</div>
      {conf.actions.map((a: any) => (
        <div key={a.step_id} className="action">
          <div>
            <span className={`tag ${a.side_effect}`}>{a.side_effect}</span> <b>{a.summary}</b>
          </div>
          <div className="mono small">
            {a.method} {a.path}
          </div>
          <div className="small muted">{a.goal}</div>
          <pre className="json">{JSON.stringify(a.args, null, 1)}</pre>
        </div>
      ))}
      <div className="row">
        <button className="primary" disabled={busy} onClick={() => onDecide(true)}>
          Approve
        </button>
        <button className="ghost" disabled={busy} onClick={() => onDecide(false)}>
          Reject
        </button>
      </div>
    </div>
  );
}
