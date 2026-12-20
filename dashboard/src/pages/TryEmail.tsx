import { FormEvent, useState } from "react";
import { send } from "../lib/api";
import type { Decision } from "../lib/types";
import { attempt, PageProps } from "../lib/useData";

export default function TryEmail({ onUnauthorized }: PageProps) {
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [result, setResult] = useState<Decision | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setResult(null);
    const err = await attempt(async () => setResult(await send<Decision>("/try", "POST", { subject, body })),
      onUnauthorized);
    setError(err);
    setBusy(false);
  }

  return (
    <section className="form">
      <h2>Try an email</h2>
      <p className="muted">
        Write an email the way a customer would and see how the AI answers with your current settings and
        knowledge base. Nothing is sent or saved.
      </p>
      <form onSubmit={run}>
        <label>
          Subject
          <input value={subject} onChange={(e) => setSubject(e.target.value)} />
        </label>
        <label>
          Email
          <textarea rows={6} value={body} onChange={(e) => setBody(e.target.value)} required
            placeholder="Hi, how long does delivery to Germany take?" />
        </label>
        <button className="primary" disabled={busy || !body.trim()}>{busy ? "Thinking…" : "Try"}</button>
      </form>
      {error && <p className="error">{error}</p>}
      {result && (
        <div className="detail result">
          <div className="row">
            <strong>{result.action === "reply" ? "The AI would reply" : "The AI would hand this to a person"}</strong>
            <span className={`badge ${result.action === "reply" ? "answered" : "escalated"}`}>
              {result.section}
            </span>
          </div>
          <pre>{result.reply}</pre>
          {result.proposed_action && (
            <p className="proposed">Proposed action: <strong>{result.proposed_action}</strong></p>
          )}
          <p className="muted">Why: {result.reason}</p>
        </div>
      )}
    </section>
  );
}
