import { FormEvent, useEffect, useState, type ReactNode } from "react";
import { send } from "../lib/api";
import { CATEGORY_LABELS } from "../lib/categories";
import type { Settings as SettingsData } from "../lib/types";
import { attempt, PageProps, useData } from "../lib/useData";
import { InboxStatus } from "../components/InboxStatus";
import { toSections, toTopics, TopicsEditor, type Topic } from "../components/TopicsEditor";
import { Button, Card, cx, ErrorText, Field, inputCls, Page, PageHeader } from "../components/ui";

const MIN_PASSWORD = 10;

function ChangePassword({ onUnauthorized }: { onUnauthorized: () => void }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setStatus(null);
    if (next !== confirm) return setError("The two new passwords don't match.");
    const err = await attempt(
      () => send("/auth/password", "POST", { current_password: current, new_password: next }),
      onUnauthorized,
    );
    setError(err);
    if (!err) {
      setCurrent("");
      setNext("");
      setConfirm("");
      setStatus("Password changed. Other devices were signed out.");
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <Field label="Current password">
        <input className={inputCls} type="password" autoComplete="current-password" required
          value={current} onChange={(e) => setCurrent(e.target.value)} />
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="New password" hint={`At least ${MIN_PASSWORD} characters.`}>
          <input className={inputCls} type="password" autoComplete="new-password" required minLength={MIN_PASSWORD}
            value={next} onChange={(e) => setNext(e.target.value)} />
        </Field>
        <Field label="Confirm new password">
          <input className={inputCls} type="password" autoComplete="new-password" required minLength={MIN_PASSWORD}
            value={confirm} onChange={(e) => setConfirm(e.target.value)} />
        </Field>
      </div>
      {error && <ErrorText>{error}</ErrorText>}
      <div className="flex items-center justify-end gap-3">
        {status && <span className="text-body-sm text-on-surface-variant">{status}</span>}
        <Button type="submit" disabled={!current || next.length < MIN_PASSWORD || !confirm}>Change password</Button>
      </div>
    </form>
  );
}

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

  async function save() {
    setStatus("Saving…");
    setFailure(null);
    const sections = toSections(topics);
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
          <dl className="grid gap-4 rounded-lg bg-surface-low px-4 py-3 text-body-sm sm:grid-cols-2">
            <div>
              <dt className="text-on-surface-variant">Category</dt>
              <dd className="mt-0.5 text-label-lg">{CATEGORY_LABELS[data.category] ?? data.category}</dd>
            </div>
            <div className="min-w-0">
              <dt className="text-on-surface-variant">Support email</dt>
              <dd className="mt-0.5 truncate text-label-lg">{data.support_email ?? "Not set"}</dd>
            </div>
          </dl>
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
          <TopicsEditor topics={topics} onChange={setTopics} />
        </Group>

        <Group title="Inbox" description="Where new customer emails come from.">
          <InboxStatus inbox={data.inbox} supportEmail={data.support_email} />
        </Group>

        <Group title="Password" description="Change the password you sign in with.">
          <ChangePassword onUnauthorized={onUnauthorized} />
        </Group>
      </div>

      <div className="sticky bottom-0 flex flex-wrap items-center justify-end gap-3 border-t border-outline-variant bg-surface/90 py-3 backdrop-blur">
        {failure && <div className="mr-auto"><ErrorText>{failure}</ErrorText></div>}
        {status && <span className="text-body-sm text-on-surface-variant">{status}</span>}
        <Button variant="primary" onClick={save}>Save changes</Button>
      </div>
    </Page>
  );
}
