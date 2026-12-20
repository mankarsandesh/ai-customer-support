import { FormEvent, useState } from "react";
import { send } from "../lib/api";
import type { Me } from "../lib/types";

type Mode = "login" | "register";

export default function Login({ onLogin }: { onLogin: (me: Me) => void }) {
  const [mode, setMode] = useState<Mode>("login");
  const [companyName, setCompanyName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const registering = mode === "register";

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const me = registering
        ? await send<Me>("/auth/register", "POST", { company_name: companyName, email, password })
        : await send<Me>("/auth/login", "POST", { email, password });
      onLogin(me);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  function switchTo(next: Mode) {
    setMode(next);
    setError(null);
  }

  return (
    <form className="login" onSubmit={submit}>
      <h1>{registering ? "Create your company account" : "Sign in"}</h1>
      {registering && (
        <label>
          Company name
          <input value={companyName} onChange={(e) => setCompanyName(e.target.value)} required autoFocus />
        </label>
      )}
      <label>
        Email
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required />
      </label>
      <label>
        Password
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete={registering ? "new-password" : "current-password"}
          minLength={registering ? 10 : undefined}
          required
        />
        {registering && <span className="muted">At least 10 characters.</span>}
      </label>
      {error && <p className="error">{error}</p>}
      <button type="submit" className="primary" disabled={busy}>
        {busy ? "Please wait…" : registering ? "Create account" : "Sign in"}
      </button>
      <p className="muted">
        {registering ? "Already have an account? " : "New here? "}
        <button type="button" className="link" onClick={() => switchTo(registering ? "login" : "register")}>
          {registering ? "Sign in" : "Create a company account"}
        </button>
      </p>
    </form>
  );
}
