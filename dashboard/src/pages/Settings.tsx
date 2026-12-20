import { useEffect, useState, type ReactNode } from "react";
import { send } from "../lib/api";
import type { Settings as SettingsData } from "../lib/types";
import { attempt, PageProps, useData } from "../lib/useData";
import { Button, Card, cx, ErrorText, Field, inputCls, Page, PageHeader, StatusPill } from "../components/ui";

type Topic = { slug: string; about: string };

const toTopics = (sections: Record<string, string>): Topic[] =>
  Object.entries(sections).map(([slug, about]) => ({ slug, about }));

const slugify = (s: string) =>
  s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40);

function Group({ title, description, aside, children }: {
  title: string; description: ReactNode; aside?: ReactNode; children?: ReactNode;
}) {
  return (
    <Card>
      <div className={cx("flex items-start justify-between gap-4 px-5 py-4", children ? "border-b border-outline-variant" : null)}>
        <div>
          <h2 className="text-title-md">{title}</h2>
          <p className="mt-0.5 text-body-sm text-on-surface-variant">{description}</p>
        </div>
        {aside}
      </div>
      {children && <div className="flex flex-col gap-5 px-5 py-5">{children}</div>}
    </Card>
  );
}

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
    setStatus(err ? null : "All changes saved");
    setFailure(err);
  }

  if (error) return <Page narrow><ErrorText>{error}</ErrorText></Page>;
  if (!data) return null;

  return (
    <Page narrow>
      <PageHeader title="Settings" description="The AI uses these details in every reply it writes for you." />

      <div className="space-y-5 pb-4">
        <Group title="Company" description="Who you are and who writes to you.">
          <Field label="Company name">
            <input className={inputCls} value={name} onChange={(e) => setName(e.target.value)} />
          </Field>
          <Field label="What you sell and who your customers are">
            <textarea className={inputCls} rows={3} value={business} onChange={(e) => setBusiness(e.target.value)}
              placeholder="an online store selling handmade kites to hobbyists in the UK" />
          </Field>
        </Group>

        <Group title="Voice" description="How replies should sound, and how they end.">
          <Field label="Tone and sign-off">
            <textarea className={inputCls} rows={3} value={tone} onChange={(e) => setTone(e.target.value)}
              placeholder={'Friendly and short. Sign off with "Best wishes, the Acme team".'} />
          </Field>
        </Group>

        <Group title="Escalation" description="Emails that go to a person instead of getting an AI reply.">
          <Field label="When to hand an email to a person"
            hint="Refunds, complaints, legal topics and order lookups always go to a person.">
            <textarea className={inputCls} rows={3} value={rules} onChange={(e) => setRules(e.target.value)}
              placeholder="Custom orders, wholesale requests, anything about invoices." />
          </Field>
        </Group>

        <Group
          title="Topics"
          description="What customers write about. Each topic gets its own entries in the knowledge base."
        >
          {topics.length > 0 && (
            <div className="overflow-hidden rounded-lg border border-outline-variant">
              <div className="hidden grid-cols-[180px_1fr_32px] gap-3 border-b border-outline-variant bg-surface-low px-3 py-2 text-label-sm text-on-surface-variant sm:grid">
                <span>Topic</span>
                <span>What belongs in it</span>
              </div>
              <ul className="divide-y divide-outline-variant">
                {topics.map((t, i) => (
                  <li key={i} className="grid gap-2 p-3 sm:grid-cols-[180px_1fr_32px] sm:items-center sm:gap-3">
                    <input className={cx(inputCls, "font-mono text-mono-sm")} value={t.slug} placeholder="shipping"
                      aria-label="Topic name"
                      onChange={(e) => setTopic(i, { slug: e.target.value })}
                      onBlur={(e) => setTopic(i, { slug: slugify(e.target.value) })} />
                    <input className={inputCls} value={t.about} placeholder="delivery times, tracking, costs"
                      aria-label="What belongs in it" onChange={(e) => setTopic(i, { about: e.target.value })} />
                    <Button variant="ghost" size="sm" icon="x" className="justify-self-end hover:text-error"
                      aria-label={`Remove ${t.slug || "topic"}`}
                      onClick={() => setTopics((ts) => ts.filter((_, j) => j !== i))} />
                  </li>
                ))}
              </ul>
            </div>
          )}
          <Button className="self-start" icon="plus" onClick={() => setTopics((ts) => [...ts, { slug: "", about: "" }])}>
            Add topic
          </Button>
        </Group>

        <Group
          title="Inbox"
          description={
            data.inbox_connected
              ? "New emails are answered using these settings."
              : "Use “Try an email” to test answers until an inbox is connected."
          }
          aside={
            <StatusPill tone={data.inbox_connected ? "success" : "neutral"}>
              {data.inbox_connected ? "Gmail connected" : "Not connected"}
            </StatusPill>
          }
        />
      </div>

      <div className="sticky bottom-0 flex flex-wrap items-center justify-end gap-3 border-t border-outline-variant bg-surface/90 py-3 backdrop-blur">
        {failure && <div className="mr-auto"><ErrorText>{failure}</ErrorText></div>}
        {status && <span className="text-body-sm text-on-surface-variant">{status}</span>}
        <Button variant="primary" onClick={save}>Save changes</Button>
      </div>
    </Page>
  );
}
