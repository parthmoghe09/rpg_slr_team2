import { NextResponse, type NextRequest } from "next/server"
import { SESSION_COOKIE, verifySessionToken } from "@/lib/auth/session"
import { entraConfig, logoutUrl } from "@/lib/auth/entra"
import { apiBaseUrl } from "@/lib/auth/backend"
import { clearSession, noStore, sameOrigin } from "@/lib/auth/http"

export const dynamic = "force-dynamic"

export async function POST(req: NextRequest) {
  if (!sameOrigin(req)) return NextResponse.json({ error: "forbidden" }, { status: 403, headers: noStore })
  const token = req.cookies.get(SESSION_COOKIE)?.value
  const user = await verifySessionToken(token)
  if (user && token) {
    // Revoke every token issued so far for this account (a copied cookie stops working too).
    await fetch(`${apiBaseUrl()}/api/session/logout`, {
      method: "POST",
      headers: { Cookie: `${SESSION_COOKIE}=${token}`, "Content-Type": "application/json" },
      body: "{}",
      cache: "no-store",
      signal: AbortSignal.timeout(4000),
    }).catch(() => undefined)
  }
  const config = entraConfig()
  // Microsoft sessions also end the Entra session so the next sign-in asks for the account again.
  const redirect = user?.provider === "microsoft" && config ? logoutUrl(config) : "/login"
  return clearSession(NextResponse.json({ redirect }, { headers: noStore }))
}
