import { useEffect, useState } from "react";
import { api } from "../lib/api";
import type { KbEntry } from "../lib/types";
import { PageProps, useData } from "../lib/useData";

function Entry({ entry }: { entry: KbEntry }) {
  const [content, setContent] = useState(entry.content);
  const [saved, setSaved] = useState(entry.content);
  const [status, setStatus] = useState<string | null>(null);
  useEffect(() => {
    setContent(entry.content);
    setSaved(entry.content);
  }, [entry.content]);

  async function save() {
    setStatus("Saving…");
    try {
      const row = await api<KbEntry>(`/knowledge-base/${entry.id}`, {
        method: "PUT",
        body: JSON.stringify({ content }),
      });
      setSaved(row.content);
      setStatus("Saved");
    } catch (e) {
      setStatus(String(e));
    }
  }

  return (
    <div className="kb-entry">
      <h4>{entry.title}</h4>
      <textarea value={content} rows={4} onChange={(e) => setContent(e.target.value)} />
      <div className="row">
        <button onClick={save} disabled={content === saved}>
          Save
        </button>
        {status && <span className="muted">{status}</span>}
      </div>
    </div>
  );
}

export default function KnowledgeBase({ onUnauthorized }: PageProps) {
  const { data, error } = useData<KbEntry[]>("/knowledge-base", onUnauthorized);
  const sections = new Map<string, KbEntry[]>();
  data?.forEach((e) => sections.set(e.section, [...(sections.get(e.section) ?? []), e]));

  return (
    <section>
      <h2>Knowledge base</h2>
      <p className="muted">Changes apply to the next email the agent answers.</p>
      {error && <p className="error">{error}</p>}
      {[...sections].map(([section, entries]) => (
        <div key={section} className="kb-section">
          <h3>{section}</h3>
          {entries.map((e) => (
            <Entry key={e.id} entry={e} />
          ))}
        </div>
      ))}
    </section>
  );
}
