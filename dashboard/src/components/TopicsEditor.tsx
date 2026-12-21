import { Button, cx, inputCls } from "./ui";

export type Topic = { slug: string; about: string };

export const toTopics = (sections: Record<string, string>): Topic[] =>
  Object.entries(sections).map(([slug, about]) => ({ slug, about }));

export const slugify = (s: string) =>
  s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40);

/** Topics with a name, as the API expects them: { slug: description }. */
export const toSections = (topics: Topic[]): Record<string, string> =>
  Object.fromEntries(topics.filter((t) => slugify(t.slug)).map((t) => [slugify(t.slug), t.about.trim()]));

export function TopicsEditor({ topics, onChange }: { topics: Topic[]; onChange: (topics: Topic[]) => void }) {
  const setTopic = (i: number, patch: Partial<Topic>) =>
    onChange(topics.map((t, j) => (j === i ? { ...t, ...patch } : t)));

  return (
    <div className="flex flex-col gap-3">
      {topics.length > 0 && (
        <div className="overflow-hidden rounded-lg border border-outline-variant">
          <div className="hidden grid-cols-[180px_1fr_32px] gap-3 border-b border-outline-variant bg-surface-low px-3 py-2 text-label-sm text-on-surface-variant sm:grid">
            <span>Topic</span>
            <span>What belongs in it</span>
          </div>
          <ul className="divide-y divide-outline-variant">
            {topics.map((t, i) => (
              <li key={i} className="grid gap-2 p-3 sm:grid-cols-[180px_1fr_32px] sm:items-center sm:gap-3">
                <input className={cx(inputCls, "font-mono text-mono-sm")} value={t.slug} placeholder="shipping"
                  aria-label="Topic name"
                  onChange={(e) => setTopic(i, { slug: e.target.value })}
                  onBlur={(e) => setTopic(i, { slug: slugify(e.target.value) })} />
                <input className={inputCls} value={t.about} placeholder="delivery times, tracking, costs"
                  aria-label="What belongs in it" onChange={(e) => setTopic(i, { about: e.target.value })} />
                <Button variant="ghost" size="sm" icon="x" className="justify-self-end hover:text-error"
                  aria-label={`Remove ${t.slug || "topic"}`}
                  onClick={() => onChange(topics.filter((_, j) => j !== i))} />
              </li>
            ))}
          </ul>
        </div>
      )}
      <Button className="self-start" icon="plus" onClick={() => onChange([...topics, { slug: "", about: "" }])}>
        Add topic
      </Button>
    </div>
  );
}
