import { useCallback, useEffect, useState } from "react";
import { api, send } from "./lib/api";
import type { Me } from "./lib/types";
import Login from "./pages/Login";
import Events from "./pages/Events";
import Tickets from "./pages/Tickets";
import KnowledgeBase from "./pages/KnowledgeBase";
import Settings from "./pages/Settings";
import TryEmail from "./pages/TryEmail";

const TABS = { Tickets, Events, "Knowledge base": KnowledgeBase, "Try an email": TryEmail, Settings } as const;
type Tab = keyof typeof TABS;

export default function App() {
  const [me, setMe] = useState<Me | null | undefined>(undefined); // undefined = still checking
  const [tab, setTab] = useState<Tab>("Tickets");

  useEffect(() => {
    api<Me>("/auth/me")
      .then(setMe)
      .catch(() => setMe(null));
  }, []);

  const onUnauthorized = useCallback(() => setMe(null), []);
  const onCompanyChange = useCallback(
    (company: Me["company"]) => setMe((m) => (m ? { ...m, company } : m)),
    [],
  );

  if (me === undefined) return null;
  if (me === null) {
    return (
      <Login
        onLogin={(m) => {
          setMe(m);
          setTab(Object.keys(m.company.sections).length ? "Tickets" : "Settings");
        }}
      />
    );
  }

  const Page = TABS[tab];
  const logout = async () => {
    await send("/auth/logout", "POST").catch(() => undefined);
    setMe(null);
  };

  return (
    <div className="app">
      <header>
        <h1>{me.company.name}</h1>
        <nav>
          {(Object.keys(TABS) as Tab[]).map((t) => (
            <button key={t} className={t === tab ? "active" : ""} onClick={() => setTab(t)}>
              {t}
            </button>
          ))}
        </nav>
        <span className="muted">{me.email}</span>
        <button className="link" onClick={logout}>
          Log out
        </button>
      </header>
      <main>
        <Page onUnauthorized={onUnauthorized} onCompanyChange={onCompanyChange} />
      </main>
    </div>
  );
}
