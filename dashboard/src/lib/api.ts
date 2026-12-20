export class Unauthorized extends Error {}

type ErrorBody = { detail?: string | { msg: string }[] };

function message(body: ErrorBody | null, status: number): string {
  const detail = body?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) return detail.map((d) => d.msg.replace(/^Value error, /, "")).join(". ");
  return `Request failed (${status})`;
}

// The session lives in an HttpOnly cookie set by the server; nothing is stored here.
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`/api${path}`, {
    ...init,
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", ...init.headers },
  });
  const body = await res.json().catch(() => null);
  if (res.status === 401 && !path.startsWith("/auth/login")) throw new Unauthorized();
  if (!res.ok) throw new Error(message(body, res.status));
  return body as T;
}

export const send = <T>(path: string, method: string, data?: unknown) =>
  api<T>(path, { method, body: data === undefined ? undefined : JSON.stringify(data) });

export const when = (iso: string) => new Date(iso).toLocaleString();
