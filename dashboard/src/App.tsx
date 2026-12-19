import { useState } from "react";
import { clearAuth, hasAuth } from "./lib/api";
import Login from "./pages/Login";
import Events from "./pages/Events";
import Tickets from "./pages/Tickets";
import KnowledgeBase from "./pages/KnowledgeBase";

const TABS = { Tickets, Events, "Knowledge base": KnowledgeBase } as const;
type Tab = keyof typeof TABS;

export default function App() {
  const [authed, setAuthed] = useState(hasAuth());
  const [tab, setTab] = useState<Tab>("Tickets");

  if (!authed) return <Login onLogin={() => setAuthed(true)} />;

  const Page = TABS[tab];
  const logout = () => {
    clearAuth();
    setAuthed(false);
  };

  return (
    <div className="app">
      <header>
        <h1>Support dashboard</h1>
        <nav>
          {(Object.keys(TABS) as Tab[]).map((t) => (
            <button key={t} className={t === tab ? "active" : ""} onClick={() => setTab(t)}>
              {t}
            </button>
          ))}
        </nav>
        <button className="link" onClick={logout}>
          Log out
        </button>
      </header>
      <main>
        <Page onUnauthorized={logout} />
      </main>
    </div>
  );
}
