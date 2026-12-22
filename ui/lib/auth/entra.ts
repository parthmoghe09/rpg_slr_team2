// Microsoft Entra ID (OpenID Connect, authorization code flow + PKCE, confidential client).
// All settings come from environment variables; nothing tenant-specific is hard-coded.

import { createHash, randomBytes } from "node:crypto"
import { createRemoteJWKSet, jwtVerify, type JWTPayload } from "jose"

export interface EntraConfig {
  tenantId: string
  clientId: string
  clientSecret: string
  redirectUri: string
  postLogoutRedirectUri?: string
  /** App role every signed-in identity must carry (Entra app-role assignment). Grants access only, never a tier. */
  requiredAppRole?: string
}

export function entraConfig(): EntraConfig | null {
  const tenantId = process.env.ENTRA_TENANT_ID
  const clientId = process.env.ENTRA_CLIENT_ID
  const clientSecret = process.env.ENTRA_CLIENT_SECRET
  const redirectUri = process.env.ENTRA_REDIRECT_URI
  if (!tenantId || !clientId || !clientSecret || !redirectUri) return null
  // A single-tenant corporate app: "common"/"organizations" would accept any Microsoft tenant.
  if (["common", "organizations", "consumers"].includes(tenantId.toLowerCase())) return null
  // Who may sign in at all must be restricted explicitly, otherwise every member of the tenant would get
  // provisioned. Either require an app role (checked on every sign-in) or confirm that the enterprise app
  // has "Assignment required = Yes" (enforced by Entra before a token is issued).
  const requiredAppRole = process.env.ENTRA_REQUIRED_APP_ROLE?.trim() || undefined
  if (!requiredAppRole && process.env.ENTRA_ASSIGNMENT_REQUIRED_CONFIRMED !== "true") {
    console.error("Microsoft SSO disabled: set ENTRA_REQUIRED_APP_ROLE or ENTRA_ASSIGNMENT_REQUIRED_CONFIRMED=true")
    return null
  }
  return {
    tenantId,
    clientId,
    clientSecret,
    redirectUri,
    postLogoutRedirectUri: process.env.ENTRA_POST_LOGOUT_REDIRECT_URI,
    requiredAppRole,
  }
}

const authority = (c: EntraConfig) => `https://login.microsoftonline.com/${encodeURIComponent(c.tenantId)}`
const b64url = (buf: Buffer) => buf.toString("base64url")

export function newPkce() {
  const verifier = b64url(randomBytes(32))
  const challenge = b64url(createHash("sha256").update(verifier).digest())
  return { verifier, challenge, state: b64url(randomBytes(16)), nonce: b64url(randomBytes(16)) }
}

export function authorizeUrl(c: EntraConfig, p: { challenge: string; state: string; nonce: string }): string {
  const u = new URL(`${authority(c)}/oauth2/v2.0/authorize`)
  u.search = new URLSearchParams({
    client_id: c.clientId,
    response_type: "code",
    redirect_uri: c.redirectUri,
    response_mode: "query",
    scope: "openid profile email",
    state: p.state,
    nonce: p.nonce,
    code_challenge: p.challenge,
    code_challenge_method: "S256",
  }).toString()
  return u.toString()
}

export function logoutUrl(c: EntraConfig): string {
  const u = new URL(`${authority(c)}/oauth2/v2.0/logout`)
  if (c.postLogoutRedirectUri) u.searchParams.set("post_logout_redirect_uri", c.postLogoutRedirectUri)
  return u.toString()
}

const jwksCache = new Map<string, ReturnType<typeof createRemoteJWKSet>>()

/** Exchanges the code and returns the verified ID token claims (signature, issuer, audience, expiry, nonce, tenant). */
export async function redeemCode(c: EntraConfig, code: string, verifier: string, nonce: string): Promise<JWTPayload> {
  const res = await fetch(`${authority(c)}/oauth2/v2.0/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      client_id: c.clientId,
      client_secret: c.clientSecret,
      grant_type: "authorization_code",
      code,
      redirect_uri: c.redirectUri,
      code_verifier: verifier,
      scope: "openid profile email",
    }),
    cache: "no-store",
  })
  const body = (await res.json().catch(() => ({}))) as { id_token?: string; error?: string; error_description?: string }
  if (!res.ok || !body.id_token) {
    throw new Error(`token_exchange_failed: ${body.error ?? res.status}`)
  }
  let jwks = jwksCache.get(c.tenantId)
  if (!jwks) {
    jwks = createRemoteJWKSet(new URL(`${authority(c)}/discovery/v2.0/keys`))
    jwksCache.set(c.tenantId, jwks)
  }
  const { payload } = await jwtVerify(body.id_token, jwks, {
    issuer: `https://login.microsoftonline.com/${c.tenantId}/v2.0`,
    audience: c.clientId,
    algorithms: ["RS256"],
    clockTolerance: 60,
  })
  if (payload.nonce !== nonce) throw new Error("nonce_mismatch")
  if (typeof payload.tid === "string" && payload.tid.toLowerCase() !== c.tenantId.toLowerCase()) throw new Error("tenant_mismatch")
  if (typeof payload.oid !== "string" || !payload.oid) throw new Error("missing_oid")
  return payload
}

/** Access gate only: true when the identity may use the application at all. Never decides a tier. */
export function hasRequiredAppRole(c: EntraConfig, claims: JWTPayload): boolean {
  if (!c.requiredAppRole) return true
  return Array.isArray(claims.roles) && claims.roles.map(String).includes(c.requiredAppRole)
}
