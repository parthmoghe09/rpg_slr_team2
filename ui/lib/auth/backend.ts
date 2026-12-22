// The application tier is owned by the API (src/api/app_store.py). The session token only proves
// identity; these helpers ask the API which tier that identity currently has.

import { SESSION_COOKIE, type UserRole } from "./session"

export interface Account {
  account_id: string
  username: string
  display_name: string
  provider: "demo" | "microsoft"
  tier: UserRole
  status: "active" | "revoked"
}

export type AccountLookup =
  | { status: "ok"; account: Account }
  | { status: "revoked" }
  | { status: "invalid" }
  | { status: "unavailable" }

export function apiBaseUrl(): string {
  return (process.env.SLR_API_INTERNAL_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "")
}

/** GET /api/me with the session token. Also provisions a first-time account with the User tier. */
export async function fetchAccount(token: string): Promise<AccountLookup> {
  try {
    const res = await fetch(`${apiBaseUrl()}/api/me`, {
      headers: { Cookie: `${SESSION_COOKIE}=${token}` },
      cache: "no-store",
      signal: AbortSignal.timeout(4000),
    })
    if (res.ok) return { status: "ok", account: (await res.json()) as Account }
    if (res.status === 403) return { status: "revoked" }
    if (res.status === 401) return { status: "invalid" }
    return { status: "unavailable" }
  } catch {
    return { status: "unavailable" }
  }
}
