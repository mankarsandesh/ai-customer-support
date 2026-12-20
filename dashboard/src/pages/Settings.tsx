import { useEffect, useState } from "react";
import { send } from "../lib/api";
import type { Settings as SettingsData } from "../lib/types";
import { attempt, PageProps, useData } from "../lib/useData";

type Topic = { slug: string; about: string };

const toTopics = (sections: Record<string, string>): Topic[] =>
  Object.entries(sections).map(([slug, about]) => ({ slug, about }));

const slugify = (s: string) =>
  s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40);

export default function Settings({ onUnauthorized, onCompanyChange }: PageProps) {
  const { data, error } = useData<SettingsData>("/settings", onUnauthorized);
  const [name, setName] = useState("");
  const [business, setBusiness] = useState("");
  const [tone, setTone] = useState("");
  const [rules, setRules] = useState("");
  const [topics, setTopics] = useState<Topic[]>([]);
  const [status, setStatus] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);

  useEffect(() => {
    if (!data) return;
    setName(data.name);
    setBusiness(data.business);
    setTone(data.tone);
    setRules(data.escalation_rules);
    setTopics(toTopics(data.sections));
  }, [data]);

  const setTopic = (i: number, patch: Partial<Topic>) =>
    setTopics((ts) => ts.map((t, j) => (j === i ? { ...t, ...patch } : t)));

  async function save() {
    setStatus("Saving…");
    setFailure(null);
    const sections = Object.fromEntries(
      topics.filter((t) => t.slug.trim()).map((t) => [slugify(t.slug), t.about.trim()]),
    );
    const err = await attempt(async () => {
      const saved = await send<SettingsData>("/settings", "PUT", {
        name, business, tone, escalation_rules: rules, sections,
      });
      setTopics(toTopics(saved.sections));
      onCompanyChange(saved);
    }, onUnauthorized);
    setStatus(err ? null : "Saved");
    setFailure(err);
  }

  if (error) return <p className="error">{error}</p>;
  if (!data) return null;

  return (
    <section className="form">
      <h2>Company settings</h2>
      <p className="muted">The AI uses these details in every reply it writes for you.</p>

      <label>
        Company name
        <input value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label>
        What you sell and who your customers are
        <textarea rows={3} value={business} onChange={(e) => setBusiness(e.target.value)}
          placeholder="an online store selling handmade kites to hobbyists in the UK" />
      </label>
      <label>
        Tone and sign-off
        <textarea rows={3} value={tone} onChange={(e) => setTone(e.target.value)}
          placeholder={'Friendly and short. Sign off with "Best wishes, the Acme team".'} />
      </label>
      <label>
        When to hand an email to a person
        <textarea rows={3} value={rules} onChange={(e) => setRules(e.target.value)}
          placeholder="Custom orders, wholesale requests, anything about invoices." />
        <span className="muted">
          Refunds, complaints, legal topics and order lookups always go to a person.
        </span>
      </label>

      <h3>Topics</h3>
      <p className="muted">
        What customers write about, for example products, shipping or returns. Each topic gets its own
        entries in the knowledge base.
      </p>
      {topics.map((t, i) => (
        <div className="topic" key={i}>
          <input value={t.slug} placeholder="shipping" aria-label="Topic name"
            onChange={(e) => setTopic(i, { slug: e.target.value })}
            onBlur={(e) => setTopic(i, { slug: slugify(e.target.value) })} />
          <input value={t.about} placeholder="delivery times, tracking, costs" aria-label="What belongs in it"
            onChange={(e) => setTopic(i, { about: e.target.value })} />
          <button onClick={() => setTopics((ts) => ts.filter((_, j) => j !== i))}>Remove</button>
        </div>
      ))}
      <button onClick={() => setTopics((ts) => [...ts, { slug: "", about: "" }])}>Add topic</button>

      <div className="row actions">
        <button className="primary" onClick={save}>Save settings</button>
        {status && <span className="muted">{status}</span>}
      </div>
      {failure && <p className="error">{failure}</p>}

      <h3>Inbox</h3>
      <p className="muted">
        {data.inbox_connected
          ? "Your Gmail inbox is connected. New emails are answered using these settings."
          : "No inbox is connected yet. Use “Try an email” to test answers until it is."}
      </p>
    </section>
  );
}
