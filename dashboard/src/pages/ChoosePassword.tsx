import { FormEvent, useState } from "react";
import { send, Unauthorized } from "../lib/api";
import type { Me } from "../lib/types";
import { SetupShell } from "../components/SetupShell";
import { Button, Card, ErrorText, Field, inputCls } from "../components/ui";

const MIN = 10;

export default function ChoosePassword({ me, onDone, onLogout, onUnauthorized }: {
  me: Me; onDone: () => void; onLogout: () => void; onUnauthorized: () => void;
}) {
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (password !== confirm) return setError("The two passwords don't match.");
    setBusy(true);
    setError(null);
    try {
      await send("/auth/password", "POST", { new_password: password });
      onDone();
    } catch (err) {
      if (err instanceof Unauthorized) return onUnauthorized();
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <SetupShell company={me.company} onLogout={onLogout}>
      <h1 className="text-headline-lg">Choose your password</h1>
      <p className="mt-1 text-body-md text-on-surface-variant">
        You signed in with a temporary password. Choose your own to continue. The temporary one stops working.
      </p>
      <Card className="mt-6">
        <form onSubmit={submit} className="flex flex-col gap-4 p-5">
          <Field label="New password" hint={`At least ${MIN} characters.`}>
            <input className={inputCls} type="password" autoComplete="new-password" autoFocus required minLength={MIN}
              value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          <Field label="Confirm new password">
            <input className={inputCls} type="password" autoComplete="new-password" required minLength={MIN}
              value={confirm} onChange={(e) => setConfirm(e.target.value)} />
          </Field>
          {error && <ErrorText>{error}</ErrorText>}
          <Button type="submit" variant="primary" disabled={busy || password.length < MIN || !confirm}
            className="self-end">
            {busy ? "Saving…" : "Save password"}
          </Button>
        </form>
      </Card>
    </SetupShell>
  );
}
