import { useState } from "react";
import { when } from "../lib/api";
import type { Message, Ticket } from "../lib/types";
import { PageProps, useData } from "../lib/useData";

export default function Tickets({ onUnauthorized }: PageProps) {
  const { data, error } = useData<Ticket[]>("/tickets", onUnauthorized);
  const [selected, setSelected] = useState<Ticket | null>(null);
  const { data: messages } = useData<Message[]>(
    selected ? `/tickets/${selected.id}/messages` : null,
    onUnauthorized,
  );

  return (
    <section className="split">
      <div className="list">
        <h2>Tickets</h2>
        {error && <p className="error">{error}</p>}
        {data?.length === 0 && <p className="muted">No tickets yet.</p>}
        {data?.map((t) => (
          <button
            key={t.id}
            className={`ticket ${selected?.id === t.id ? "active" : ""}`}
            onClick={() => setSelected(t)}
          >
            <div className="row">
              <strong>{t.subject || "(no subject)"}</strong>
              <span className={`badge ${t.status}`}>{t.status}</span>
            </div>
            <div className="muted">
              {t.customer_email} · {t.category ?? "unclassified"} · {when(t.updated_at)}
            </div>
          </button>
        ))}
      </div>
      <div className="detail">
        {!selected && <p className="muted">Select a ticket to read the conversation.</p>}
        {selected && (
          <>
            <h2>{selected.subject}</h2>
            {selected.proposed_action && (
              <p className="proposed">
                Proposed action: <strong>{selected.proposed_action}</strong>
              </p>
            )}
            {messages?.map((m) => (
              <article key={m.id} className={`message ${m.direction}`}>
                <div className="muted">
                  {m.direction === "in" ? m.sender : "Support"} · {when(m.created_at)}
                </div>
                <pre>{m.body}</pre>
              </article>
            ))}
          </>
        )}
      </div>
    </section>
  );
}
