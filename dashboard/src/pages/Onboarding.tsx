import { useEffect, useState } from "react";
import { send } from "../lib/api";
import { CATEGORY_LABELS } from "../lib/categories";
import type { Company, Me, Settings, Suggestions } from "../lib/types";
import { attempt, useData } from "../lib/useData";
import { InboxStatus } from "../components/InboxStatus";
import { SetupShell } from "../components/SetupShell";
import { toSections, toTopics, TopicsEditor, type Topic } from "../components/TopicsEditor";
import { Button, Card, cx, ErrorText, Field, inputCls } from "../components/ui";

const STEPS = ["Your business", "Topics", "Your inbox"] as const;

export default function Onboarding({ me, onDone, onLogout, onUnauthorized }: {
  me: Me; onDone: (company: Company) => void; onLogout: () => void; onUnauthorized: () => void;
}) {
  const company = me.company;
  const { data: suggested } = useData<Suggestions>("/onboarding/suggestions", onUnauthorized);
  const { data: settings } = useData<Settings>("/settings", onUnauthorized);
  const [step, setStep] = useState(0);
  const [business, setBusiness] = useState(company.business);
  const [tone, setTone] = useState(company.tone);
  const [rules, setRules] = useState(company.escalation_rules);
  const [topics, setTopics] = useState<Topic[]>(toTopics(company.sections));
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Prefill from the category, without overwriting anything already filled in.
  useEffect(() => {
    if (!suggested) return;
    setTone((t) => t || suggested.tone);
    setTopics((ts) => (ts.length ? ts : toTopics(suggested.topics)));
  }, [suggested]);

  const sections = toSections(topics);
  const canContinue = step === 0 ? business.trim().length > 0 : step === 1 ? Object.keys(sections).length > 0 : true;

  async function finish() {
    setBusy(true);
    setError(null);
    let saved: Settings | null = null;
    const err = await attempt(async () => {
      saved = await send<Settings>("/onboarding/complete", "POST", {
        business, tone, escalation_rules: rules, sections,
      });
    }, onUnauthorized);
    setBusy(false);
    if (err) return setError(err);
    if (saved) onDone(saved);
  }

  return (
    <SetupShell company={company} onLogout={onLogout}>
      <p className="text-label-lg text-on-surface-variant">
        Step {step + 1} of {STEPS.length}
      </p>
      <h1 className="mt-1 text-headline-lg">{STEPS[step]}</h1>
      <ol className="mt-4 grid grid-cols-3 gap-2" aria-label="Setup progress">
        {STEPS.map((label, i) => (
          <li key={label} className="min-w-0">
            <span className={cx("block h-1 rounded-full transition-colors duration-220",
              i <= step ? "bg-primary" : "bg-surface-container")} />
            <span className={cx("mt-2 block truncate text-label-sm",
              i === step ? "text-on-surface" : "text-on-surface-variant")}>
              {label}
            </span>
          </li>
        ))}
      </ol>

      <Card className="mt-6">
        <div key={step} className="flex animate-enter flex-col gap-5 p-5">
          {step === 0 && (
            <>
              <p className="text-body-md text-on-surface-variant">
                The AI uses this in every reply it writes for {company.name}.
                {CATEGORY_LABELS[company.category] && (
                  <> Suggestions for {CATEGORY_LABELS[company.category]} are filled in; change anything.</>
                )}
              </p>
              <Field label="What you sell and who your customers are">
                <textarea className={inputCls} rows={4} autoFocus value={business}
                  onChange={(e) => setBusiness(e.target.value)}
                  placeholder="an online store selling handmade kites to hobbyists in the UK" />
              </Field>
              <Field label="Tone and sign-off" hint="How replies should sound, and how they end.">
                <textarea className={inputCls} rows={3} value={tone} onChange={(e) => setTone(e.target.value)} />
              </Field>
            </>
          )}

          {step === 1 && (
            <>
              <p className="text-body-md text-on-surface-variant">
                What customers write about. Each topic gets its own entries in the knowledge base, which you
                fill in next. Keep at least one.
              </p>
              <TopicsEditor topics={topics} onChange={setTopics} />
              <Field label="When to hand an email to a person"
                hint="Refunds, complaints, legal topics and order lookups always go to a person.">
                <textarea className={inputCls} rows={3} value={rules} onChange={(e) => setRules(e.target.value)}
                  placeholder="Custom orders, wholesale requests, anything about invoices." />
              </Field>
            </>
          )}

          {step === 2 && (
            <>
              <p className="text-body-md text-on-surface-variant">
                Customer emails come from your support inbox. You can change your business details and topics any time in Settings.
              </p>
              {settings && <InboxStatus inbox={settings.inbox} supportEmail={company.support_email} />}
            </>
          )}

          {error && <ErrorText>{error}</ErrorText>}
        </div>

        <div className="flex items-center justify-between gap-3 border-t border-outline-variant px-5 py-3">
          <Button variant="ghost" icon="back" onClick={() => setStep((s) => s - 1)}
            className={step === 0 ? "invisible" : undefined}>
            Back
          </Button>
          {step < STEPS.length - 1 ? (
            <Button variant="primary" disabled={!canContinue} onClick={() => setStep((s) => s + 1)}>
              Continue
            </Button>
          ) : (
            <Button variant="primary" icon="check" disabled={busy} onClick={finish}>
              {busy ? "Finishing…" : "Finish setup"}
            </Button>
          )}
        </div>
      </Card>
    </SetupShell>
  );
}
