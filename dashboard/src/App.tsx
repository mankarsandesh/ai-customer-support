import { useCallback, useEffect, useState } from "react";
import { api, send } from "./lib/api";
import type { Me } from "./lib/types";
import { Avatar, Button, cx, Icon, ThemeToggle, type IconName } from "./components/ui";
import Login from "./pages/Login";
import ChoosePassword from "./pages/ChoosePassword";
import Onboarding from "./pages/Onboarding";
import Events from "./pages/Events";
import Tickets from "./pages/Tickets";
import KnowledgeBase from "./pages/KnowledgeBase";
import Settings from "./pages/Settings";
import TryEmail from "./pages/TryEmail";

const TABS = {
  Tickets: { page: Tickets, icon: "inbox" },
  Events: { page: Events, icon: "pulse" },
  "Knowledge base": { page: KnowledgeBase, icon: "book" },
  "Try an email": { page: TryEmail, icon: "send" },
  Settings: { page: Settings, icon: "sliders" },
} satisfies Record<string, { page: unknown; icon: IconName }>;
type Tab = keyof typeof TABS;

export default function App() {
  const [me, setMe] = useState<Me | null | undefined>(undefined); // undefined = still checking
  const [tab, setTab] = useState<Tab>("Tickets");
  const [navOpen, setNavOpen] = useState(false);

  useEffect(() => {
    api<Me>("/auth/me")
      .then(setMe)
      .catch(() => setMe(null));
  }, []);

  useEffect(() => {
    if (!navOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setNavOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [navOpen]);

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

  const logout = async () => {
    await send("/auth/logout", "POST").catch(() => undefined);
    setMe(null);
  };
  const refreshMe = () =>
    api<Me>("/auth/me")
      .then(setMe)
      .catch(() => setMe(null));

  // First sign-in: choose a password, then (for a new company) fill in the business details.
  if (me.must_change_password) {
    return <ChoosePassword me={me} onDone={refreshMe} onLogout={logout} onUnauthorized={onUnauthorized} />;
  }
  if (!me.company.onboarded) {
    return (
      <Onboarding
        me={me}
        onLogout={logout}
        onUnauthorized={onUnauthorized}
        onDone={(company) => {
          onCompanyChange(company);
          setTab("Knowledge base"); // next job: write entries for the new topics
        }}
      />
    );
  }

  const Page = TABS[tab].page;
  const go = (t: Tab) => {
    setTab(t);
    setNavOpen(false);
  };

  const brand = (
    <div className="flex min-w-0 items-center gap-3">
      <Avatar name={me.company.name} brand />
      <div className="min-w-0">
        <p className="truncate text-title-md text-on-surface">{me.company.name}</p>
        <p className="text-label-sm text-on-surface-variant">Support desk</p>
      </div>
    </div>
  );

  return (
    <div className="min-h-dvh bg-surface md:grid md:grid-cols-[240px_1fr]">
      {/* Mobile top bar */}
      <div className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-outline-variant bg-surface-low px-3 md:hidden">
        <Button variant="ghost" icon="menu" aria-label="Open navigation" onClick={() => setNavOpen(true)} />
        {brand}
      </div>

      {/* Mobile scrim */}
      {navOpen && (
        <div className="fixed inset-0 z-30 animate-fade bg-licorice/40 md:hidden" onClick={() => setNavOpen(false)} aria-hidden />
      )}

      {/* Navigation rail (slide-over drawer below 768px) */}
      <aside
        className={cx(
          "fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-outline-variant bg-surface-low",
          "transition-transform duration-220 ease-enter",
          navOpen ? "translate-x-0 shadow-float" : "-translate-x-full",
          "md:sticky md:top-0 md:z-auto md:h-dvh md:w-auto md:translate-x-0 md:shadow-none md:transition-none",
        )}
        aria-label="Main navigation"
      >
        <div className="flex h-16 items-center justify-between gap-2 px-4">
          {brand}
          <Button variant="ghost" size="sm" icon="x" aria-label="Close navigation" className="md:hidden"
            onClick={() => setNavOpen(false)} />
        </div>

        <nav className="flex flex-1 flex-col gap-0.5 px-3 pt-2">
          {(Object.keys(TABS) as Tab[]).map((t) => {
            const active = t === tab;
            return (
              <button
                key={t}
                onClick={() => go(t)}
                aria-current={active ? "page" : undefined}
                className={cx(
                  "flex h-9 items-center gap-3 rounded-lg px-3 text-left text-label-lg transition-colors duration-120 ease-out",
                  "focus-visible:outline-2 focus-visible:outline-primary",
                  active
                    ? "bg-primary-container text-on-primary-container"
                    : "text-on-surface-variant hover:bg-surface-container hover:text-on-surface",
                )}
              >
                <Icon name={TABS[t].icon} className="size-4.5" />
                {t}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-outline-variant p-3">
          <div className="flex items-center gap-2 px-1">
            <p className="min-w-0 flex-1 truncate text-body-sm text-on-surface-variant" title={me.email}>
              {me.email}
            </p>
            <ThemeToggle />
            <Button variant="ghost" size="sm" icon="logout" aria-label="Log out" title="Log out" onClick={logout} />
          </div>
        </div>
      </aside>

      <main className="min-w-0">
        <div key={tab}>
          <Page onUnauthorized={onUnauthorized} onCompanyChange={onCompanyChange} />
        </div>
      </main>
    </div>
  );
}
