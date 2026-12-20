export type EventRow = {
  id: number;
  gmail_message_id: string;
  status: "processing" | "processed" | "skipped" | "failed";
  attempts: number;
  error: string | null;
  result: Record<string, unknown> | null;
  created_at: string;
};

export type Ticket = {
  id: number;
  gmail_thread_id: string;
  customer_email: string;
  subject: string;
  category: string | null;
  status: "open" | "answered" | "escalated";
  proposed_action: string | null;
  updated_at: string;
};

export type Message = {
  id: number;
  direction: "in" | "out";
  sender: string;
  body: string;
  created_at: string;
};

export type KbEntry = {
  id: number;
  section: string;
  title: string;
  content: string;
  updated_at: string;
};

export type Company = {
  slug: string;
  name: string;
  business: string;
  tone: string;
  escalation_rules: string;
  sections: Record<string, string>;
};

export type Settings = Company & { inbox_connected: boolean };

export type Me = { email: string; company: Company };

export type Decision = {
  action: "reply" | "escalate";
  section: string;
  reply: string;
  reason: string;
  proposed_action: string | null;
};
