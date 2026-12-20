import { useEffect, useMemo, useState } from "react";
import { short, stamp } from "../lib/api";
import type { Message, Ticket } from "../lib/types";
import { PageProps, useData } from "../lib/useData";
import { Alert, Avatar, Button, CountBadge, cx, Empty, ErrorText, Kbd, SearchInput, StatusPill } from "../components/ui";

const FILTERS = [
  { key: "all", label: "All" },
  { key: "escalated", label: "Needs review" },
  { key: "open", label: "Open" },
  { key: "answered", label: "Answered" },
] as const;
type Filter = (typeof FILTERS)[number]["key"];

const topicLabel = (t: Ticket) => (t.category ? t.category.replace(/-/g, " ") : "Unclassified");

export default function Tickets({ onUnauthorized }: PageProps) {
  const { data, error } = useData<Ticket[]>("/tickets", onUnauthorized);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [query, setQuery] = useState("");
  const { data: messages } = useData<Message[]>(
    selectedId !== null ? `/tickets/${selectedId}/messages` : null,
    onUnauthorized,
  );

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (data ?? []).filter(
      (t) =>
        (filter === "all" || t.status === filter) &&
        (!q || t.subject.toLowerCase().includes(q) || t.customer_email.toLowerCase().includes(q)),
    );
  }, [data, filter, query]);
  const count = (f: Filter) => (data ?? []).filter((t) => f === "all" || t.status === f).length;
  const selected = data?.find((t) => t.id === selectedId) ?? null;

  // J / K move through the queue, Escape closes the ticket.
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if ((e.target as HTMLElement).closest("input, textarea, select, [contenteditable]")) return;
      if (e.key === "Escape") return setSelectedId(null);
      if ((e.key !== "j" && e.key !== "k") || !shown.length) return;
      const i = shown.findIndex((t) => t.id === selectedId);
      const next = i === -1 ? 0 : e.key === "j" ? Math.min(i + 1, shown.length - 1) : Math.max(i - 1, 0);
      setSelectedId(shown[next].id);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [shown, selectedId]);

  useEffect(() => {
    if (selectedId !== null) document.getElementById(`ticket-${selectedId}`)?.scrollIntoView({ block: "nearest" });
  }, [selectedId]);

  return (
    <div
      className={cx(
        "grid h-[calc(100dvh-3.5rem)] md:h-dvh lg:grid-cols-[360px_minmax(0,1fr)]",
        selected && "2xl:grid-cols-[360px_minmax(0,1fr)_300px]",
      )}
    >
      {/* ---------- Queue ---------- */}
      <section
        className={cx("flex min-h-0 flex-col border-outline-variant bg-surface-lowest lg:border-r", selected && "max-lg:hidden")}
        aria-label="Ticket queue"
      >
        <header className="space-y-3 border-b border-outline-variant px-4 pt-5 pb-3">
          <div className="flex items-center gap-2">
            <h1 className="text-headline-md">Tickets</h1>
            {data && <CountBadge>{data.length}</CountBadge>}
          </div>
          <SearchInput value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search subject or customer"
            aria-label="Search tickets" />
          <div className="-mx-1 flex gap-1 overflow-x-auto px-1" role="tablist" aria-label="Filter by status">
            {FILTERS.map(({ key, label }) => (
              <button
                key={key}
                role="tab"
                aria-selected={filter === key}
                onClick={() => setFilter(key)}
                className={cx(
                  "inline-flex h-7 shrink-0 items-center gap-1.5 rounded-full px-2.5 text-label-sm transition-colors duration-120 ease-out",
                  filter === key
                    ? "bg-primary-container text-on-primary-container"
                    : "text-on-surface-variant hover:bg-surface-low hover:text-on-surface",
                )}
              >
                {label}
                <span className="tabular-nums opacity-70">{count(key)}</span>
              </button>
            ))}
          </div>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto">
          {error && <div className="p-4"><ErrorText>{error}</ErrorText></div>}
          {data && shown.length === 0 && (
            <Empty icon="inbox" title={data.length ? "No matching tickets" : "No tickets yet"}>
              {data.length ? "Try another filter or search." : "Tickets appear once the desk handles an email."}
            </Empty>
          )}
          <ul>
            {shown.map((t) => {
              const active = t.id === selectedId;
              return (
                <li key={t.id}>
                  <button
                    id={`ticket-${t.id}`}
                    onClick={() => setSelectedId(t.id)}
                    aria-current={active || undefined}
                    className={cx(
                      "block w-full border-b border-outline-variant px-4 py-3 text-left transition-colors duration-120 ease-out",
                      "focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary",
                      active ? "bg-primary-container" : "hover:bg-surface-low",
                    )}
                  >
                    <div className="flex items-baseline gap-2">
                      <span className="min-w-0 flex-1 truncate text-label-lg text-on-surface">{t.customer_email}</span>
                      <time className="shrink-0 text-label-sm text-on-surface-variant tabular-nums" dateTime={t.updated_at}>
                        {short(t.updated_at)}
                      </time>
                    </div>
                    <p className="mt-0.5 truncate text-body-sm text-on-surface">{t.subject || "(no subject)"}</p>
                    <div className="mt-2 flex items-center gap-2">
                      <StatusPill status={t.status} />
                      <span className="truncate text-label-sm text-on-surface-variant capitalize">{topicLabel(t)}</span>
                    </div>
                  </button>
                </li>
              );
            })}
          </ul>
        </div>

        <footer className="hidden items-center gap-1.5 border-t border-outline-variant px-4 py-2.5 text-body-sm text-on-surface-variant lg:flex">
          <Kbd>J</Kbd>
          <Kbd>K</Kbd>
          <span className="ml-1">to move between tickets</span>
        </footer>
      </section>

      {/* ---------- Conversation ---------- */}
      <section className={cx("min-h-0 overflow-y-auto", !selected && "max-lg:hidden")} aria-label="Conversation">
        {!selected && (
          <div className="grid h-full place-items-center">
            <Empty icon="mail" title="No ticket selected">
              Pick a ticket from the queue to read the conversation.
            </Empty>
          </div>
        )}
        {selected && (
          <article key={selected.id} className="animate-enter">
            <header className="sticky top-0 z-10 border-b border-outline-variant bg-surface/95 px-4 py-4 backdrop-blur md:px-6">
              <Button variant="ghost" size="sm" icon="back" className="-ml-2 mb-2 lg:hidden" onClick={() => setSelectedId(null)}>
                Tickets
              </Button>
              <div className="flex items-start gap-3">
                <h2 className="min-w-0 flex-1 text-headline-md">{selected.subject || "(no subject)"}</h2>
                <span className="mt-1 font-mono text-mono-sm text-on-surface-variant">#{selected.id}</span>
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-body-sm text-on-surface-variant">
                <StatusPill status={selected.status} />
                <span className="capitalize">{topicLabel(selected)}</span>
                <span aria-hidden>·</span>
                <span className="truncate">{selected.customer_email}</span>
              </div>
            </header>

            <div className="mx-auto max-w-3xl space-y-4 px-4 py-6 md:px-6">
              {selected.proposed_action && (
                <div className="2xl:hidden">
                  <Alert tone="warning" title="Proposed action">{selected.proposed_action}</Alert>
                </div>
              )}

              {messages?.map((m) => {
                const out = m.direction === "out";
                return (
                  <div
                    key={m.id}
                    className={cx(
                      "rounded-xl border p-4 shadow-card",
                      out ? "border-primary-container bg-primary-container/50" : "border-outline-variant bg-surface-lowest",
                    )}
                  >
                    <div className="flex items-center gap-3">
                      <Avatar name={out ? "S" : m.sender} brand={out} />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-label-lg">{out ? "Support" : m.sender}</p>
                        <p className="text-label-sm text-on-surface-variant tabular-nums">{stamp(m.created_at)}</p>
                      </div>
                    </div>
                    <p className="mt-3 whitespace-pre-wrap text-body-md text-on-surface">{m.body}</p>
                  </div>
                );
              })}
            </div>
          </article>
        )}
      </section>

      {/* ---------- Customer context (wide screens) ---------- */}
      {selected && (
        <aside className="hidden min-h-0 overflow-y-auto border-l border-outline-variant bg-surface-low 2xl:block" aria-label="Ticket details">
          <div className="space-y-6 p-5">
            <section>
              <h3 className="text-label-sm text-on-surface-variant">Customer</h3>
              <div className="mt-3 flex items-center gap-3">
                <Avatar name={selected.customer_email} />
                <p className="min-w-0 truncate text-label-lg">{selected.customer_email}</p>
              </div>
            </section>

            <section>
              <h3 className="text-label-sm text-on-surface-variant">Ticket</h3>
              <dl className="mt-3 space-y-2.5 text-body-sm">
                {[
                  ["Status", <StatusPill key="s" status={selected.status} />],
                  ["Topic", <span key="t" className="capitalize">{topicLabel(selected)}</span>],
                  ["Updated", <span key="u" className="tabular-nums">{stamp(selected.updated_at)}</span>],
                  ["Ticket", <span key="i" className="font-mono text-mono-sm">#{selected.id}</span>],
                  ["Messages", <span key="m" className="tabular-nums">{messages?.length ?? "–"}</span>],
                ].map(([label, value]) => (
                  <div key={label as string} className="flex items-center justify-between gap-3">
                    <dt className="text-on-surface-variant">{label}</dt>
                    <dd className="min-w-0 truncate text-on-surface">{value}</dd>
                  </div>
                ))}
              </dl>
            </section>

            {selected.proposed_action && <Alert tone="warning" title="Proposed action">{selected.proposed_action}</Alert>}
          </div>
        </aside>
      )}
    </div>
  );
}
