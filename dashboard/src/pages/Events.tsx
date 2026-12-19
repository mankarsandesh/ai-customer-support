import { useState } from "react";
import { api, when } from "../lib/api";
import type { EventRow } from "../lib/types";
import { PageProps, useData } from "../lib/useData";

export default function Events({ onUnauthorized }: PageProps) {
  const { data, error, reload } = useData<EventRow[]>("/events", onUnauthorized);
  const [polling, setPolling] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  async function pollNow() {
    setPolling(true);
    try {
      const { handled } = await api<{ handled: number }>("/poll", { method: "POST" });
      setNote(`Checked inbox: ${handled} new message(s).`);
      await reload();
    } catch (e) {
      setNote(String(e));
    } finally {
      setPolling(false);
    }
  }

  return (
    <section>
      <div className="toolbar">
        <h2>Events</h2>
        <button onClick={pollNow} disabled={polling}>
          {polling ? "Checking…" : "Check inbox now"}
        </button>
        {note && <span className="muted">{note}</span>}
      </div>
      {error && <p className="error">{error}</p>}
      <table>
        <thead>
          <tr>
            <th>Received</th>
            <th>Status</th>
            <th>Attempts</th>
            <th>Decision</th>
            <th>Error</th>
          </tr>
        </thead>
        <tbody>
          {data?.map((e) => (
            <tr key={e.id}>
              <td>{when(e.created_at)}</td>
              <td>
                <span className={`badge ${e.status}`}>{e.status}</span>
              </td>
              <td>{e.attempts}</td>
              <td>{e.result ? String(e.result.action ?? e.result.reason ?? "") : ""}</td>
              <td className="muted">{e.error}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {data?.length === 0 && <p className="muted">No emails processed yet.</p>}
    </section>
  );
}
