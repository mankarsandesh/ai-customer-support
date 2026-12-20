import { useState } from "react";
import { api, stamp, when } from "../lib/api";
import type { EventRow } from "../lib/types";
import { PageProps, useData } from "../lib/useData";
import { Button, Card, cx, Empty, ErrorText, Page, PageHeader, StatusPill } from "../components/ui";

function decision(e: EventRow): string {
  const r = e.result;
  if (!r) return "";
  if (r.action === "reply") return "Replied";
  if (r.action === "escalate") return "Escalated to human";
  return String(r.action ?? r.reason ?? "");
}

function Stat({ label, value, sub, alert }: { label: string; value: number | string; sub?: string; alert?: boolean }) {
  return (
    <Card className="px-5 py-4">
      <p className="text-label-lg text-on-surface-variant">{label}</p>
      <p className={cx("mt-2 text-[28px] leading-8 font-semibold tracking-tight tabular-nums", alert ? "text-error" : "text-on-surface")}>
        {value}
      </p>
      {sub && <p className="mt-1 text-body-sm text-on-surface-variant">{sub}</p>}
    </Card>
  );
}

export default function Events({ onUnauthorized }: PageProps) {
  const { data, error, reload } = useData<EventRow[]>("/events", onUnauthorized);
  const [polling, setPolling] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  async function pollNow() {
    setPolling(true);
    try {
      const { handled } = await api<{ handled: number }>("/poll", { method: "POST" });
      setNote(`Checked inbox: ${handled} new message(s).`);
      await reload();
    } catch (e) {
      setNote(String(e));
    } finally {
      setPolling(false);
    }
  }

  const n = (s: EventRow["status"]) => data?.filter((e) => e.status === s).length ?? 0;
  const total = data?.length ?? 0;
  const pct = (x: number) => (total ? `${((x / total) * 100).toFixed(1)}% of emails` : undefined);

  return (
    <Page>
      <PageHeader
        title="Events"
        description="Every email the desk picked up from your inbox, and what it did with it."
        actions={
          <>
            {note && <span className="text-body-sm text-on-surface-variant">{note}</span>}
            <Button variant="primary" icon="refresh" onClick={pollNow} disabled={polling}
              className={polling ? "[&_svg]:animate-spin" : undefined}>
              {polling ? "Checking…" : "Check inbox"}
            </Button>
          </>
        }
      />
      {error && <div className="mb-6"><ErrorText>{error}</ErrorText></div>}

      {data && data.length > 0 && (
        <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
          <Stat label="Emails received" value={total} />
          <Stat label="Processed" value={n("processed")} sub={pct(n("processed"))} />
          <Stat label="Skipped" value={n("skipped")} sub={pct(n("skipped"))} />
          <Stat label="Failed" value={n("failed")} sub={pct(n("failed"))} alert={n("failed") > 0} />
        </div>
      )}

      <Card className="overflow-hidden">
        {data?.length === 0 ? (
          <Empty icon="pulse" title="No emails processed yet">Check the inbox to pull in new mail.</Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-body-md">
              <thead>
                <tr className="border-b border-outline-variant bg-surface-low text-label-sm text-on-surface-variant">
                  <th className="px-4 py-2.5 font-medium">Received</th>
                  <th className="px-4 py-2.5 font-medium">Status</th>
                  <th className="px-4 py-2.5 text-right font-medium">Attempts</th>
                  <th className="px-4 py-2.5 font-medium">Decision</th>
                  <th className="px-4 py-2.5 font-medium">Error</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant">
                {data?.map((e) => (
                  <tr key={e.id} className="transition-colors duration-120 ease-out hover:bg-surface-low">
                    <td className="px-4 py-3 whitespace-nowrap text-on-surface-variant tabular-nums" title={when(e.created_at)}>
                      {stamp(e.created_at)}
                    </td>
                    <td className="px-4 py-3"><StatusPill status={e.status} /></td>
                    <td className="px-4 py-3 text-right tabular-nums">{e.attempts}</td>
                    <td className="px-4 py-3 whitespace-nowrap">{decision(e)}</td>
                    <td className="max-w-xs truncate px-4 py-3 text-body-sm text-error" title={e.error ?? ""}>{e.error}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </Page>
  );
}
