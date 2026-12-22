import { NextResponse, type NextRequest } from "next/server"
import { SESSION_COOKIE, sessionConfigured, verifySessionToken } from "@/lib/auth/session"
import { demoLoginEnabled } from "@/lib/auth/demo-accounts"
import { entraConfig } from "@/lib/auth/entra"
import { fetchAccount } from "@/lib/auth/backend"
import { clearSession, noStore } from "@/lib/auth/http"

export const dynamic = "force-dynamic"

export async function GET(req: NextRequest) {
  const token = req.cookies.get(SESSION_COOKIE)?.value
  const identity = await verifySessionToken(token)
  const methods = { demo: demoLoginEnabled(), microsoft: entraConfig() !== null }
  if (!identity || !token) {
    return NextResponse.json({ user: null, methods, configured: sessionConfigured() }, { headers: noStore })
  }

  // The tier comes from the API, not from the token, so a Master Admin's change applies at once.
  const lookup = await fetchAccount(token)
  if (lookup.status === "revoked" || lookup.status === "invalid") {
    const reason = lookup.status === "revoked" ? "revoked" : "expired"
    return clearSession(NextResponse.json({ user: null, methods, configured: true, reason }, { headers: noStore }))
  }
  const user =
    lookup.status === "ok"
      ? { ...identity, role: lookup.account.tier, tierVerified: true }
      : { ...identity, tierVerified: false } // API unreachable: last known tier, API calls will fail anyway
  return NextResponse.json({ user, methods, configured: true }, { headers: noStore })
}
