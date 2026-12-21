import { useState } from "react";
import { send, short } from "../lib/api";
import type { KbEntry, Settings } from "../lib/types";
import { attempt, PageProps, useData } from "../lib/useData";
import { Button, Card, CountBadge, cx, Empty, ErrorText, Icon, Page, PageHeader, SearchInput } from "../components/ui";

/* Inline-editable fields: they read as text until hovered or focused. */
const titleCls = cx(
  "-mx-2 w-[calc(100%+1rem)] rounded-lg border border-transparent bg-transparent px-2 py-1 text-title-md text-on-surface",
  "placeholder:text-on-surface-variant/70 transition-[border-color,background-color] duration-120 ease-out",
  "hover:border-outline-variant focus:border-primary focus:bg-surface-lowest focus:outline-none focus:ring-3 focus:ring-primary-container",
);
const bodyCls = cx(
  "-mx-2 w-[calc(100%+1rem)] resize-y rounded-lg border border-transparent bg-transparent px-2 py-1.5 text-body-md text-on-surface-variant",
  "placeholder:text-on-surface-variant/70 transition-[border-color,background-color] duration-120 ease-out",
  "hover:border-outline-variant focus:border-primary focus:bg-surface-lowest focus:text-on-surface focus:outline-none focus:ring-3 focus:ring-primary-container",
);

const topicName = (slug: string) => slug.replace(/-/g, " ");

type EntryProps = { entry: KbEntry; reload: () => void; onUnauthorized: () => void };

function Entry({ entry, reload, onUnauthorized }: EntryProps) {
  const [title, setTitle] = useState(entry.title);
  const [content, setContent] = useState(entry.content);
  const [status, setStatus] = useState<string | null>(null);
  const changed = title !== entry.title || content !== entry.content;

  async function save() {
    setStatus("Saving…");
    const err = await attempt(() => send(`/knowledge-base/${entry.id}`, "PUT", { title, content }), onUnauthorized);
    setStatus(err ?? "Saved");
    if (!err) reload();
  }

  async function remove() {
    if (!window.confirm(`Delete “${entry.title}”?`)) return;
    const err = await attempt(() => send(`/knowledge-base/${entry.id}`, "DELETE"), onUnauthorized);
    if (err) setStatus(err);
    else reload();
  }

  return (
    <Card className={cx("group flex flex-col px-4 pt-3 pb-3 transition-colors duration-120", changed && "border-primary")}>
      <input className={titleCls} value={title} onChange={(e) => setTitle(e.target.value)} aria-label="Title" />
      <textarea className={cx(bodyCls, "mt-1 flex-1")} value={content} rows={4}
        onChange={(e) => setContent(e.target.value)} aria-label="Content" />
      <div className="mt-2 flex items-center justify-between gap-3 border-t border-outline-variant pt-3">
        <span className="text-label-sm text-on-surface-variant tabular-nums">
          {status ?? (changed ? "Unsaved changes" : `Updated ${short(entry.updated_at)}`)}
        </span>
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="sm" icon="x" aria-label={`Delete ${entry.title}`} title="Delete"
            className="opacity-0 group-hover:opacity-100 focus-visible:opacity-100 hover:text-error max-md:opacity-100"
            onClick={remove} />
          <Button variant={changed ? "primary" : "secondary"} size="sm" onClick={save}
            disabled={!changed || !title.trim() || !content.trim()}>
            Save changes
          </Button>
        </div>
      </div>
    </Card>
  );
}

type NewProps = { section: string; reload: () => void; onUnauthorized: () => void };

function NewEntry({ section, reload, onUnauthorized }: NewProps) {
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function add() {
    const err = await attempt(() => send("/knowledge-base", "POST", { section, title, content }), onUnauthorized);
    setError(err);
    if (!err) {
      setTitle("");
      setContent("");
      setOpen(false);
      reload();
    }
  }

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className={cx(
          "flex min-h-40 flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-outline-variant",
          "text-label-lg text-on-surface-variant transition-colors duration-120 ease-out",
          "hover:border-primary hover:bg-surface-lowest hover:text-on-surface focus-visible:outline-2 focus-visible:outline-primary",
        )}
      >
        <Icon name="plus" />
        Add entry
      </button>
    );
  }
  return (
    <Card className="flex animate-enter flex-col border-primary px-4 pt-3 pb-3 shadow-float">
      <input className={titleCls} value={title} placeholder="Title, e.g. Delivery times" autoFocus
        onChange={(e) => setTitle(e.target.value)} aria-label="Title" />
      <textarea className={cx(bodyCls, "mt-1")} value={content} rows={4}
        placeholder="Plain facts the AI may use in replies." onChange={(e) => setContent(e.target.value)} aria-label="Content" />
      {error && <div className="mt-2"><ErrorText>{error}</ErrorText></div>}
      <div className="mt-2 flex items-center justify-end gap-2 border-t border-outline-variant pt-3">
        <Button variant="ghost" size="sm" onClick={() => setOpen(false)}>Cancel</Button>
        <Button variant="primary" size="sm" onClick={add} disabled={!title.trim() || !content.trim()}>Add entry</Button>
      </div>
    </Card>
  );
}

export default function KnowledgeBase({ onUnauthorized }: PageProps) {
  const { data, error, reload } = useData<KbEntry[]>("/knowledge-base", onUnauthorized);
  const { data: settings } = useData<Settings>("/settings", onUnauthorized);
  const [query, setQuery] = useState("");
  if (!data || !settings) return <Page>{error && <ErrorText>{error}</ErrorText>}</Page>;

  const q = query.trim().toLowerCase();
  const matches = (e: KbEntry) => !q || e.title.toLowerCase().includes(q) || e.content.toLowerCase().includes(q);
  const topics = Object.entries(settings.sections).map(([section, about]) => ({
    section,
    about,
    entries: data.filter((e) => e.section === section),
    shown: data.filter((e) => e.section === section && matches(e)),
  }));
  const visible = q ? topics.filter((t) => t.shown.length) : topics;

  return (
    <Page>
      <PageHeader
        title="Knowledge base"
        description="The AI answers only from these entries. Write plain facts, one subject per entry. Changes apply to the next email."
        actions={
          topics.length > 0 && (
            <SearchInput className="w-full sm:w-64" value={query} onChange={(e) => setQuery(e.target.value)}
              placeholder="Search entries" aria-label="Search entries" />
          )
        }
      />

      {topics.length === 0 ? (
        <Card>
          <Empty icon="book" title="No topics yet">Add your topics in Settings first, then come back to add entries.</Empty>
        </Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Topic index */}
          <nav className="lg:col-span-3" aria-label="Topics">
            <div className="lg:sticky lg:top-8">
              <p className="mb-2 px-3 text-label-sm text-on-surface-variant">Topics</p>
              <ul className="flex gap-1 overflow-x-auto lg:flex-col">
                {topics.map((t) => (
                  <li key={t.section} className="shrink-0">
                    <a
                      href={`#kb-${t.section}`}
                      className="flex h-9 items-center justify-between gap-3 rounded-lg px-3 text-label-lg text-on-surface-variant capitalize transition-colors duration-120 ease-out hover:bg-surface-container hover:text-on-surface"
                    >
                      {topicName(t.section)}
                      <CountBadge>{q ? t.shown.length : t.entries.length}</CountBadge>
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          </nav>

          {/* Entries */}
          <div className="space-y-10 lg:col-span-9">
            {visible.length === 0 && (
              <Card><Empty icon="search" title="No entries match">Try a different word.</Empty></Card>
            )}
            {visible.map((t) => (
              <section key={t.section} id={`kb-${t.section}`} className="scroll-mt-6">
                <div className="mb-3">
                  <h2 className="text-headline-md capitalize">{topicName(t.section)}</h2>
                  {t.about && <p className="text-body-sm text-on-surface-variant">{t.about}</p>}
                </div>
                <div className="grid gap-4 md:grid-cols-2">
                  {t.shown.map((e) => (
                    <Entry key={`${e.id}-${e.updated_at}`} entry={e} reload={reload} onUnauthorized={onUnauthorized} />
                  ))}
                  {!q && <NewEntry section={t.section} reload={reload} onUnauthorized={onUnauthorized} />}
                </div>
              </section>
            ))}
          </div>
        </div>
      )}
    </Page>
  );
}
