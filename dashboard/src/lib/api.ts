const KEY = "support-auth";

export class Unauthorized extends Error {}

export function setAuth(username: string, password: string) {
  sessionStorage.setItem(KEY, btoa(`${username}:${password}`));
}

export function clearAuth() {
  sessionStorage.removeItem(KEY);
}

export function hasAuth() {
  return sessionStorage.getItem(KEY) !== null;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`/api${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Basic ${sessionStorage.getItem(KEY) ?? ""}`,
      ...init.headers,
    },
  });
  if (res.status === 401) {
    clearAuth();
    throw new Unauthorized();
  }
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json() as Promise<T>;
}

export const when = (iso: string) => new Date(iso).toLocaleString();
