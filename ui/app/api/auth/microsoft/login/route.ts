import { NextResponse, type NextRequest } from "next/server"
import { SignJWT } from "jose"
import { authorizeUrl, entraConfig, newPkce } from "@/lib/auth/entra"
import { sessionConfigured } from "@/lib/auth/session"
import { OIDC_COOKIE } from "@/lib/auth/http"

export const dynamic = "force-dynamic"


export async function GET(req: NextRequest) {
  const config = entraConfig()
  if (!config || !sessionConfigured()) {
    return NextResponse.redirect(new URL("/login?error=sso_not_configured", req.url))
  }
  const pkce = newPkce()
  // state, nonce and the PKCE verifier travel in a short-lived signed, httpOnly cookie.
  const flow = await new SignJWT({ state: pkce.state, nonce: pkce.nonce, verifier: pkce.verifier })
    .setProtectedHeader({ alg: "HS256" })
    .setIssuedAt()
    .setExpirationTime("10m")
    .sign(new TextEncoder().encode(process.env.SLR_SESSION_SECRET))
  const res = NextResponse.redirect(authorizeUrl(config, pkce))
  res.cookies.set(OIDC_COOKIE, flow, {
    httpOnly: true,
    sameSite: "lax",
    secure: new URL(config.redirectUri).protocol === "https:",
    path: "/api/auth/microsoft",
    maxAge: 600,
  })
  return res
}
