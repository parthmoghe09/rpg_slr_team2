import { NextResponse, type NextRequest } from "next/server"
import { jwtVerify, type JWTPayload } from "jose"
import { entraConfig, hasRequiredAppRole, redeemCode } from "@/lib/auth/entra"
import { fetchAccount } from "@/lib/auth/backend"
import { createSessionToken, ROLE_HOME } from "@/lib/auth/session"
import { OIDC_COOKIE, withSession } from "@/lib/auth/http"

export const dynamic = "force-dynamic"

// Redirect targets are built from the configured redirect URI's origin, not from the request's Host header.
function appUrl(req: NextRequest, path: string) {
  const config = entraConfig()
  return new URL(path, config ? new URL(config.redirectUri).origin : req.url)
}

function fail(req: NextRequest, code: string) {
  const res = NextResponse.redirect(appUrl(req, `/login?error=${encodeURIComponent(code)}`))
  res.cookies.set(OIDC_COOKIE, "", { path: "/api/auth/microsoft", maxAge: 0 })
  return res
}

export async function GET(req: NextRequest) {
  const config = entraConfig()
  if (!config) return fail(req, "sso_not_configured")

  const params = req.nextUrl.searchParams
  if (params.get("error")) {
    // e.g. access_denied when the user cancels or is not assigned to the app in Entra.
    return fail(req, params.get("error") === "access_denied" ? "sso_denied" : "sso_failed")
  }

  const code = params.get("code")
  const state = params.get("state")
  const flowToken = req.cookies.get(OIDC_COOKIE)?.value
  if (!code || !state || !flowToken) return fail(req, "sso_failed")

  let flow: JWTPayload
  try {
    flow = (await jwtVerify(flowToken, new TextEncoder().encode(process.env.SLR_SESSION_SECRET), { algorithms: ["HS256"] })).payload
  } catch {
    return fail(req, "sso_expired")
  }
  if (flow.state !== state || typeof flow.verifier !== "string" || typeof flow.nonce !== "string") {
    return fail(req, "sso_failed")
  }

  let claims
  try {
    claims = await redeemCode(config, code, flow.verifier, flow.nonce)
  } catch (e) {
    console.error("Microsoft sign-in failed:", e instanceof Error ? e.message : e)
    return fail(req, "sso_failed")
  }

  // Access gate (Entra app-role assignment). Identities without it are never provisioned.
  if (!hasRequiredAppRole(config, claims)) return fail(req, "sso_not_assigned")

  // Microsoft establishes identity only. The application tier is provisioned (User by default) and
  // managed by the API; Entra roles, groups or e-mail addresses never raise it.
  const username = String(claims.preferred_username ?? claims.email ?? claims.oid ?? claims.sub)
  const identity = {
    sub: `entra:${String(claims.tid ?? config.tenantId)}:${String(claims.oid ?? claims.sub)}`,
    username,
    name: String(claims.name ?? username),
    role: "user" as const,
    provider: "microsoft" as const,
  }
  const lookup = await fetchAccount(await createSessionToken(identity))
  if (lookup.status === "revoked") return fail(req, "revoked")
  if (lookup.status !== "ok") return fail(req, "sso_failed")
  const user = { ...identity, role: lookup.account.tier }
  const res = NextResponse.redirect(appUrl(req, ROLE_HOME[user.role]))
  res.cookies.set(OIDC_COOKIE, "", { path: "/api/auth/microsoft", maxAge: 0 })
  return withSession(res, user)
}
