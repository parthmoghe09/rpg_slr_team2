// Signed session token shared by the Next.js server (route handlers, proxy.ts) and the FastAPI
// backend (src/api/auth.py). Both verify the same HS256 token with SLR_SESSION_SECRET, so a role can
// only come from the server that issued it; editing the cookie or localStorage cannot raise it.

import { randomUUID } from "node:crypto"
import { SignJWT, jwtVerify } from "jose"

export type UserRole = "user" | "admin" | "master"
export type AuthProvider = "demo" | "microsoft"

export interface SessionUser {
  sub: string
  username: string
  name: string
  role: UserRole
  provider: AuthProvider
}

export const SESSION_COOKIE = "slr_session"
export const ROLES: readonly UserRole[] = ["user", "admin", "master"]
const ISSUER = "ceat-slr-ui"
const AUDIENCE = "ceat-slr-api"

export function sessionTtlSeconds(): number {
  const v = Number(process.env.SLR_SESSION_TTL_SECONDS)
  return Number.isFinite(v) && v >= 60 ? Math.floor(v) : 8 * 60 * 60
}

function secretKey(): Uint8Array | null {
  const s = process.env.SLR_SESSION_SECRET
  if (!s || s.length < 32) return null
  return new TextEncoder().encode(s)
}

export function sessionConfigured(): boolean {
  return secretKey() !== null
}

export async function createSessionToken(user: SessionUser): Promise<string> {
  const key = secretKey()
  if (!key) throw new Error("SLR_SESSION_SECRET is missing or shorter than 32 characters")
  return new SignJWT({ username: user.username, name: user.name, role: user.role, provider: user.provider })
    .setProtectedHeader({ alg: "HS256", typ: "JWT" })
    .setSubject(user.sub)
    .setJti(randomUUID()) // per-session id: sign-out revokes exactly this session (and any copy of it)
    .setIssuer(ISSUER)
    .setAudience(AUDIENCE)
    .setIssuedAt()
    .setExpirationTime(`${sessionTtlSeconds()}s`)
    .sign(key)
}

export async function verifySessionToken(token: string | undefined): Promise<SessionUser | null> {
  const key = secretKey()
  if (!token || !key) return null
  try {
    const { payload } = await jwtVerify(token, key, { issuer: ISSUER, audience: AUDIENCE, algorithms: ["HS256"] })
    const role = payload.role
    const provider = payload.provider
    if (typeof payload.sub !== "string" || !ROLES.includes(role as UserRole)) return null
    if (provider !== "demo" && provider !== "microsoft") return null
    return {
      sub: payload.sub,
      username: String(payload.username ?? payload.sub),
      name: String(payload.name ?? payload.username ?? payload.sub),
      role: role as UserRole,
      provider,
    }
  } catch {
    return null
  }
}

export function sessionCookieOptions(maxAge = sessionTtlSeconds()) {
  const secure = process.env.SLR_COOKIE_SECURE
    ? process.env.SLR_COOKIE_SECURE === "true"
    : process.env.NODE_ENV === "production"
  return { httpOnly: true, sameSite: "lax" as const, secure, path: "/", maxAge }
}

export const ROLE_HOME: Record<UserRole, string> = {
  user: "/user/slr-prediction",
  admin: "/admin/slr-prediction",
  master: "/master/slr-prediction",
}
