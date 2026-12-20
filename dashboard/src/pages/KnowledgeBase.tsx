import { useState } from "react";
import { send } from "../lib/api";
import type { KbEntry, Settings } from "../lib/types";
import { attempt, PageProps, useData } from "../lib/useData";

type EntryProps = { entry: KbEntry; reload: () => void; onUnauthorized: () => void };

function Entry({ entry, reload, onUnauthorized }: EntryProps) {
  const [title, setTitle] = useState(entry.title);
  const [content, setContent] = useState(entry.content);
  const [status, setStatus] = useState<string | null>(null);
  const changed = title !== entry.title || content !== entry.content;

  async function save() {
    setStatus("Saving…");
    const err = await attempt(() => send(`/knowledge-base/${entry.id}`, "PUT", { title, content }), onUnauthorized);
    setStatus(err ?? "Saved");
    if (!err) reload();
  }

  async function remove() {
    if (!window.confirm(`Delete “${entry.title}”?`)) return;
    const err = await attempt(() => send(`/knowledge-base/${entry.id}`, "DELETE"), onUnauthorized);
    if (err) setStatus(err);
    else reload();
  }

  return (
    <div className="kb-entry">
      <input className="title" value={title} onChange={(e) => setTitle(e.target.value)} aria-label="Title" />
      <textarea value={content} rows={4} onChange={(e) => setContent(e.target.value)} />
      <div className="row">
        <div className="toolbar">
          <button onClick={save} disabled={!changed || !title.trim() || !content.trim()}>Save</button>
          {status && <span className="muted">{status}</span>}
        </div>
        <button className="link danger" onClick={remove}>Delete</button>
      </div>
    </div>
  );
}

type NewProps = { section: string; reload: () => void; onUnauthorized: () => void };

function NewEntry({ section, reload, onUnauthorized }: NewProps) {
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function add() {
    const err = await attempt(() => send("/knowledge-base", "POST", { section, title, content }), onUnauthorized);
    setError(err);
    if (!err) {
      setTitle("");
      setContent("");
      setOpen(false);
      reload();
    }
  }

  if (!open) return <button onClick={() => setOpen(true)}>Add entry</button>;
  return (
    <div className="kb-entry new">
      <input className="title" value={title} placeholder="Title, e.g. Delivery times" autoFocus
        onChange={(e) => setTitle(e.target.value)} />
      <textarea value={content} rows={4} placeholder="Plain facts the AI may use in replies."
        onChange={(e) => setContent(e.target.value)} />
      {error && <p className="error">{error}</p>}
      <div className="toolbar">
        <button className="primary" onClick={add} disabled={!title.trim() || !content.trim()}>Add</button>
        <button onClick={() => setOpen(false)}>Cancel</button>
      </div>
    </div>
  );
}

export default function KnowledgeBase({ onUnauthorized }: PageProps) {
  const { data, error, reload } = useData<KbEntry[]>("/knowledge-base", onUnauthorized);
  const { data: settings } = useData<Settings>("/settings", onUnauthorized);
  if (!data || !settings) return error ? <p className="error">{error}</p> : null;

  const topics = Object.entries(settings.sections);
  return (
    <section>
      <h2>Knowledge base</h2>
      <p className="muted">
        The AI answers only from these entries. Write plain facts, one subject per entry. Changes apply to
        the next email.
      </p>
      {topics.length === 0 && <p>Add your topics in Settings first, then come back to add entries.</p>}
      {topics.map(([section, about]) => (
        <div key={section} className="kb-section">
          <h3>
            {section} <span className="muted">{about}</span>
          </h3>
          {data.filter((e) => e.section === section).map((e) => (
            <Entry key={`${e.id}-${e.updated_at}`} entry={e} reload={reload} onUnauthorized={onUnauthorized} />
          ))}
          <NewEntry section={section} reload={reload} onUnauthorized={onUnauthorized} />
        </div>
      ))}
    </section>
  );
}
