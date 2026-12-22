// Simulated-IdP tests for lib/auth/entra.ts (NOT a real Microsoft tenant).
// A local RSA key plays Entra; global fetch is stubbed for the token and JWKS endpoints, so the real
// verification code (signature, issuer, audience, tenant, nonce, expiry, app-role gate) is exercised.
// Run: node --experimental-strip-types tests/oidc.test.mjs   (from ui/)
import assert from "node:assert/strict"
import { generateKeyPair, exportJWK, SignJWT } from "jose"

const TENANT = "11111111-2222-3333-4444-555555555555"
const CLIENT = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
Object.assign(process.env, {
  ENTRA_TENANT_ID: TENANT, ENTRA_CLIENT_ID: CLIENT, ENTRA_CLIENT_SECRET: "test-secret",
  ENTRA_REDIRECT_URI: "http://localhost:3000/api/auth/microsoft/callback", ENTRA_REQUIRED_APP_ROLE: "SLR.Access",
})
const entra = await import("../lib/auth/entra.ts")

const { privateKey, publicKey } = await generateKeyPair("RS256")
const other = await generateKeyPair("RS256")
const jwk = { ...(await exportJWK(publicKey)), kid: "k1", alg: "RS256", use: "sig" }
let idToken = ""
globalThis.fetch = async (url) => {
  const u = String(url)
  if (u.endsWith("/discovery/v2.0/keys")) return new Response(JSON.stringify({ keys: [jwk] }), { headers: { "content-type": "application/json" } })
  if (u.endsWith("/oauth2/v2.0/token")) return new Response(JSON.stringify({ id_token: idToken }), { headers: { "content-type": "application/json" } })
  throw new Error("unexpected fetch " + u)
}

async function sign(claims, { key = privateKey, exp = "10m" } = {}) {
  return new SignJWT({ tid: TENANT, oid: "oid-1", nonce: "n1", roles: ["SLR.Access"], preferred_username: "a@ceat.example", ...claims })
    .setProtectedHeader({ alg: "RS256", kid: "k1" })
    .setIssuer(claims.iss ?? `https://login.microsoftonline.com/${TENANT}/v2.0`)
    .setAudience(claims.aud ?? CLIENT)
    .setIssuedAt()
    .setExpirationTime(exp)
    .sign(key)
}

const config = entra.entraConfig()
assert.ok(config, "config loads with a required app role")
const results = []
async function expectOk(name, claims) {
  idToken = await sign(claims)
  const c = await entra.redeemCode(config, "code", "verifier", "n1")
  results.push(["PASS", name]); return c
}
async function expectFail(name, claims, opts, nonce = "n1") {
  idToken = await sign(claims, opts)
  try { await entra.redeemCode(config, "code", "verifier", nonce); results.push(["FAIL", name + " (accepted)"]) }
  catch (e) { results.push(["PASS", `${name} -> ${e.code ?? e.message}`]) }
}

const good = await expectOk("valid ID token accepted", {})
assert.equal(entra.hasRequiredAppRole(config, good), true)
await expectFail("wrong issuer (other tenant)", { iss: "https://login.microsoftonline.com/99999999-0000-0000-0000-000000000000/v2.0" })
await expectFail("wrong tenant claim", { tid: "99999999-0000-0000-0000-000000000000" })
await expectFail("wrong audience", { aud: "someone-else" })
await expectFail("expired", {}, { exp: "-5m" })
await expectFail("signed by another key", {}, { key: other.privateKey })
await expectFail("nonce mismatch / replay", {}, undefined, "different-nonce")
await expectFail("missing oid", { oid: "" })
idToken = await sign({ roles: [] })
const noRole = await entra.redeemCode(config, "code", "v", "n1")
results.push([entra.hasRequiredAppRole(config, noRole) ? "FAIL" : "PASS", "identity without required app role is denied"])

// configuration safety
for (const [name, env, ok] of [
  ["multi-tenant authority rejected", { ENTRA_TENANT_ID: "common" }, false],
  ["no access restriction -> SSO disabled", { ENTRA_REQUIRED_APP_ROLE: "", ENTRA_ASSIGNMENT_REQUIRED_CONFIRMED: "" }, false],
  ["assignment-required confirmation enables SSO", { ENTRA_REQUIRED_APP_ROLE: "", ENTRA_ASSIGNMENT_REQUIRED_CONFIRMED: "true" }, true],
]) {
  const saved = { ...process.env }
  Object.assign(process.env, env)
  const origErr = console.error; console.error = () => {}
  results.push([(entra.entraConfig() !== null) === ok ? "PASS" : "FAIL", name])
  console.error = origErr
  process.env = saved
}
const p = entra.newPkce()
const u = new URL(entra.authorizeUrl(config, p))
results.push([u.searchParams.get("code_challenge_method") === "S256" && u.searchParams.get("state") === p.state && u.searchParams.get("nonce") === p.nonce && !u.href.includes("test-secret") ? "PASS" : "FAIL", "authorize URL: PKCE S256, state, nonce, no secret"])
results.push([new URL(entra.logoutUrl({ ...config, postLogoutRedirectUri: "http://localhost:3000/login" })).searchParams.get("post_logout_redirect_uri") === "http://localhost:3000/login" ? "PASS" : "FAIL", "logout URL carries post-logout redirect"])

for (const [s, n] of results) console.log(s, n)
process.exit(results.some(([s]) => s === "FAIL") ? 1 : 0)
