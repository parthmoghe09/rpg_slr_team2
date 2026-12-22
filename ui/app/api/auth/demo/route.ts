import { NextResponse, type NextRequest } from "next/server"
import { checkDemoCredentials, demoLoginEnabled } from "@/lib/auth/demo-accounts"
import { createSessionToken, sessionConfigured } from "@/lib/auth/session"
import { fetchAccount } from "@/lib/auth/backend"
import { noStore, sameOrigin, withSession } from "@/lib/auth/http"

export const dynamic = "force-dynamic"

// Brute-force throttle: 10 failed attempts per address+username per 5 minutes (per server process).
const WINDOW_MS = 5 * 60 * 1000
const MAX_FAILURES = 10
const failures = new Map<string, number[]>()

function throttleKey(req: NextRequest, username: string) {
  const ip = req.headers.get("x-forwarded-for")?.split(",")[0]?.trim() || req.headers.get("x-real-ip") || "local"
  return `${ip}|${username.toLowerCase()}`
}

function recentFailures(key: string) {
  const now = Date.now()
  const list = (failures.get(key) ?? []).filter((t) => now - t < WINDOW_MS)
  failures.set(key, list)
  return list
}

export async function POST(req: NextRequest) {
  if (!sameOrigin(req)) return NextResponse.json({ error: "forbidden" }, { status: 403, headers: noStore })
  if (!demoLoginEnabled()) return NextResponse.json({ error: "demo_disabled" }, { status: 404, headers: noStore })
  if (!sessionConfigured()) return NextResponse.json({ error: "auth_not_configured" }, { status: 503, headers: noStore })

  const body = (await req.json().catch(() => null)) as { username?: unknown; password?: unknown } | null
  const username = typeof body?.username === "string" ? body.username.trim() : ""
  const password = typeof body?.password === "string" ? body.password : ""
  const key = throttleKey(req, username)
  // Address-independent ceiling too, since X-Forwarded-For can be forged when not set by a trusted proxy.
  const userKey = `*|${username.toLowerCase()}`
  if (recentFailures(key).length >= MAX_FAILURES || recentFailures(userKey).length >= MAX_FAILURES * 3) {
    return NextResponse.json({ error: "rate_limited" }, { status: 429, headers: { ...noStore, "Retry-After": "300" } })
  }
  const account = checkDemoCredentials(username, password)
  if (!account) {
    recentFailures(key).push(Date.now())
    recentFailures(userKey).push(Date.now())
    return NextResponse.json({ error: "invalid_credentials" }, { status: 401, headers: noStore })
  }
  failures.delete(key)
  failures.delete(userKey)

  // Identity is established here; the tier is whatever the API has on record for this account.
  const identity = { sub: `demo:${account.username}`, username: account.username, name: account.username, role: account.role, provider: "demo" as const }
  const lookup = await fetchAccount(await createSessionToken(identity))
  if (lookup.status === "revoked") return NextResponse.json({ error: "revoked" }, { status: 403, headers: noStore })
  if (lookup.status !== "ok") return NextResponse.json({ error: "api_unavailable" }, { status: 503, headers: noStore })
  const user = { ...identity, role: lookup.account.tier }
  return withSession(NextResponse.json({ user }, { headers: noStore }), user)
}
