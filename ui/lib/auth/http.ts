import { NextResponse, type NextRequest } from "next/server"
import { createSessionToken, SESSION_COOKIE, sessionCookieOptions, type SessionUser } from "./session"

/** Rejects cross-site state-changing requests (SameSite=Lax cookies are the second layer). */
export function sameOrigin(req: NextRequest): boolean {
  const origin = req.headers.get("origin")
  if (!origin) return req.headers.get("sec-fetch-site") !== "cross-site"
  const allowed = (process.env.SLR_ALLOWED_ORIGINS ?? "").split(",").map((o) => o.trim()).filter(Boolean)
  return origin === req.nextUrl.origin || allowed.includes(origin)
}

export async function withSession<T extends NextResponse>(res: T, user: SessionUser): Promise<T> {
  res.cookies.set(SESSION_COOKIE, await createSessionToken(user), sessionCookieOptions())
  return res
}

export function clearSession<T extends NextResponse>(res: T): T {
  res.cookies.set(SESSION_COOKIE, "", sessionCookieOptions(0))
  return res
}

export const noStore = { "Cache-Control": "no-store" }

/** Short-lived cookie carrying OIDC state, nonce and PKCE verifier between login and callback. */
export const OIDC_COOKIE = "slr_oidc"
