import { FormEvent, useState } from "react";
import { send } from "../lib/api";
import type { Me } from "../lib/types";
import { Button, ErrorText, Field, Icon, inputCls, ThemeToggle } from "../components/ui";

export default function Login({ onLogin }: { onLogin: (me: Me) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onLogin(await send<Me>("/auth/login", "POST", { email, password }));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-dvh bg-surface lg:grid-cols-2">
      {/* Product panel: always Kale, in both themes */}
      <section className="hidden flex-col justify-between bg-kale p-12 text-white lg:flex">
        <div className="flex items-center gap-3">
          <span className="grid size-8 place-items-center rounded-lg bg-matcha text-kale">
            <Icon name="mail" className="size-4" />
          </span>
          <span className="text-title-md">Support desk</span>
        </div>

        <div className="max-w-md">
          <h2 className="text-[32px] leading-10 font-semibold tracking-tight">
            Every customer email, answered in your voice.
          </h2>
          <p className="mt-3 text-body-md text-white/70">
            The desk reads your inbox, replies from your knowledge base, and hands anything delicate to a person
            with a note on what to do next.
          </p>

          <div className="mt-10 space-y-3">
            <div className="rounded-xl border border-white/10 bg-white/5 p-4">
              <p className="text-label-sm text-white/50">Customer</p>
              <p className="mt-1 text-body-md text-white/90">Hi, how long does delivery to Germany take?</p>
            </div>
            <div className="ml-8 rounded-xl bg-white p-4 text-licorice shadow-float">
              <div className="flex items-center justify-between">
                <p className="text-label-sm text-[#52524A]">AI draft</p>
                <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EBF5D6] px-2 py-0.5 text-label-sm text-kale">
                  <span className="size-1.5 rounded-full bg-[#136F46]" />
                  Reply
                </span>
              </div>
              <p className="mt-1 text-body-md">Orders to Germany usually arrive in 3–5 working days. Best wishes, the team.</p>
            </div>
          </div>
        </div>

        <div aria-hidden />
      </section>

      {/* Form */}
      <section className="relative flex items-center justify-center px-6 py-16">
        <ThemeToggle className="absolute top-4 right-4" />
        <form onSubmit={submit} className="w-full max-w-sm animate-enter">
          <h1 className="text-headline-lg">Sign in</h1>
          <p className="mt-1 text-body-md text-on-surface-variant">Welcome to your support desk.</p>

          <div className="mt-8 flex flex-col gap-4">
            <Field label="Email">
              <input className={inputCls} type="email" value={email} onChange={(e) => setEmail(e.target.value)}
                autoComplete="email" required autoFocus />
            </Field>
            <Field label="Password">
              <input
                className={inputCls}
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                required
              />
            </Field>

            {error && <ErrorText>{error}</ErrorText>}

            <Button type="submit" variant="primary" disabled={busy} className="mt-2 h-10 w-full">
              {busy ? "Please wait…" : "Sign in"}
            </Button>
          </div>

          <p className="mt-6 text-center text-body-sm text-on-surface-variant">
            Accounts are set up by your provider. Ask them if you need a login or a password reset.
          </p>
        </form>
      </section>
    </div>
  );
}
