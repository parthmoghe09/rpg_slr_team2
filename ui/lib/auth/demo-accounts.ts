import { timingSafeEqual } from "node:crypto"
import type { UserRole } from "./session"

// Demo/development accounts. Checked on the server only (they used to ship in the client bundle).
// Enabled by default outside production; set SLR_DEMO_LOGIN_ENABLED=false to turn them off, or
// SLR_DEMO_LOGIN_ENABLED=true to keep them for a production demo deployment.
const DEMO_ACCOUNTS: { username: string; password: string; role: UserRole }[] = [
  { username: "user.rpg", password: "user01", role: "user" },
  { username: "admin.rpg", password: "admin01", role: "admin" },
  { username: "master.rpg", password: "master01", role: "master" },
]

export function demoLoginEnabled(): boolean {
  const v = process.env.SLR_DEMO_LOGIN_ENABLED
  if (process.env.NODE_ENV !== "production") return v !== "false"
  // Production: off unless enabled AND explicitly acknowledged (the demo passwords are public).
  return v === "true" && process.env.SLR_DEMO_LOGIN_PRODUCTION_ACK === "public-demo-passwords"
}

function safeEqual(a: string, b: string): boolean {
  const ab = Buffer.from(a)
  const bb = Buffer.from(b)
  return ab.length === bb.length && timingSafeEqual(ab, bb)
}

export function checkDemoCredentials(username: string, password: string): { username: string; role: UserRole } | null {
  if (!demoLoginEnabled()) return null
  const account = DEMO_ACCOUNTS.find((a) => a.username === username)
  // Compare against a dummy when the user is unknown so timing does not reveal valid usernames.
  const ok = safeEqual(password, account?.password ?? "\u0000invalid\u0000")
  return account && ok ? { username: account.username, role: account.role } : null
}
