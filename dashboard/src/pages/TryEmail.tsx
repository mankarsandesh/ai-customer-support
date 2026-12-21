import { FormEvent, useState } from "react";
import { send } from "../lib/api";
import type { Decision } from "../lib/types";
import { attempt, PageProps } from "../lib/useData";
import { Alert, Button, Card, ErrorText, Field, Icon, inputCls, Page, PageHeader, StatusPill } from "../components/ui";

export default function TryEmail({ onUnauthorized }: PageProps) {
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [result, setResult] = useState<Decision | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function draft() {
    setBusy(true);
    setResult(null);
    const err = await attempt(async () => setResult(await send<Decision>("/try", "POST", { subject, body })),
      onUnauthorized);
    setError(err);
    setBusy(false);
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    draft();
  };

  return (
    <Page>
      <PageHeader
        title="Try an email"
        description="Write an email the way a customer would and see how the AI answers with your current settings and knowledge base. Nothing is sent or saved."
      />

      <div className="grid items-start gap-6 lg:grid-cols-2">
        {/* Customer email */}
        <Card>
          <form onSubmit={onSubmit}>
            <div className="border-b border-outline-variant px-5 py-4">
              <h2 className="text-title-md">Customer email</h2>
            </div>
            <div className="flex flex-col gap-4 px-5 py-5">
              <Field label="Subject">
                <input className={inputCls} value={subject} onChange={(e) => setSubject(e.target.value)}
                  placeholder="Delivery to Germany" />
              </Field>
              <Field label="Message">
                <textarea className={inputCls} rows={10} value={body} onChange={(e) => setBody(e.target.value)} required
                  placeholder="Hi, how long does delivery to Germany take?" />
              </Field>
            </div>
            <div className="flex items-center justify-between gap-3 border-t border-outline-variant px-5 py-3">
              <span className="text-body-sm text-on-surface-variant">Nothing is sent or saved.</span>
              <Button variant="primary" icon="draft" disabled={busy || !body.trim()}>
                {busy ? "Drafting…" : "Draft reply"}
              </Button>
            </div>
          </form>
        </Card>

        {/* AI draft */}
        <div className="lg:sticky lg:top-8">
          {error && <ErrorText>{error}</ErrorText>}

          {!result && !error && !busy && (
            <div className="flex min-h-90 flex-col items-center justify-center rounded-xl border border-dashed border-outline-variant px-8 text-center">
              <span className="mb-3 grid size-10 place-items-center rounded-full bg-surface-low text-on-surface-variant">
                <Icon name="draft" />
              </span>
              <p className="text-title-md">The AI draft appears here</p>
              <p className="mt-1 max-w-xs text-body-sm text-on-surface-variant">
                You'll see the reply it would send, or why it would hand the email to a person.
              </p>
            </div>
          )}

          {busy && (
            <Card className="space-y-3 p-5" aria-busy>
              <p className="text-label-lg text-on-surface-variant">Reading your knowledge base…</p>
              {[100, 92, 96, 60].map((w, i) => (
                <div key={i} className="h-3 animate-pulse rounded-full bg-surface-container" style={{ width: `${w}%` }} />
              ))}
            </Card>
          )}

          {result && (
            <Card className="animate-enter overflow-hidden">
              <div className="flex flex-wrap items-center gap-2 border-b border-outline-variant px-5 py-4">
                <Icon name="draft" className="text-on-surface-variant" />
                <h2 className="mr-auto text-title-md">AI draft</h2>
                <StatusPill status={result.action} />
                <StatusPill tone="info"><span className="capitalize">{result.section}</span></StatusPill>
              </div>

              <div className="space-y-4 px-5 py-5">
                <p className="text-body-sm text-on-surface-variant">
                  {result.action === "reply"
                    ? "The AI would send this reply."
                    : "The AI would hand this email to a person and send this holding reply."}
                </p>
                <div className="rounded-xl border border-outline-variant bg-surface px-4 py-3.5">
                  <p className="whitespace-pre-wrap text-body-md">{result.reply}</p>
                </div>
                {result.proposed_action && (
                  <Alert tone="warning" title="Proposed action">{result.proposed_action}</Alert>
                )}
                <Alert tone="info" title="Why">{result.reason}</Alert>
              </div>

              <div className="flex justify-end border-t border-outline-variant px-5 py-3">
                <Button icon="refresh" onClick={draft} disabled={busy}>Regenerate</Button>
              </div>
            </Card>
          )}
        </div>
      </div>
    </Page>
  );
}
