import type { Inbox } from "../lib/types";
import { Icon, StatusPill } from "./ui";

const PILL = {
  connected: { tone: "success", label: "Connected" },
  waiting: { tone: "neutral", label: "Waiting for connection" },
  needs_reconnect: { tone: "error", label: "Needs reconnecting" },
} as const;

export function inboxText(inbox: Inbox, supportEmail: string | null): string {
  const address = inbox.email ?? supportEmail;
  if (inbox.status === "connected") {
    return address ? `Connected as ${address}. New emails are answered using your settings.`
      : "Your Gmail inbox is connected. New emails are answered using your settings.";
  }
  if (inbox.status === "needs_reconnect") {
    return `Gmail stopped accepting the connection${address ? ` for ${address}` : ""}. Contact your provider to reconnect it.`;
  }
  return `We'll connect ${address ?? "your support inbox"} with you. Until then, use “Try an email” to test answers.`;
}

export function InboxStatus({ inbox, supportEmail }: { inbox: Inbox; supportEmail: string | null }) {
  const pill = PILL[inbox.status];
  return (
    <div className="flex items-start gap-3 rounded-xl border border-outline-variant bg-surface-lowest p-4">
      <span className="grid size-9 shrink-0 place-items-center rounded-full bg-surface-low text-on-surface-variant">
        <Icon name="mail" />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <p className="truncate text-label-lg">{inbox.email ?? supportEmail ?? "Support inbox"}</p>
          <StatusPill tone={pill.tone}>{pill.label}</StatusPill>
        </div>
        <p className="mt-1 text-body-sm text-on-surface-variant">{inboxText(inbox, supportEmail)}</p>
      </div>
    </div>
  );
}
