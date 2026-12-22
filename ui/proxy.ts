import { NextResponse, type NextRequest } from "next/server"
import { ROLE_HOME, ROLES, SESSION_COOKIE, verifySessionToken, type UserRole } from "@/lib/auth/session"
import { fetchAccount } from "@/lib/auth/backend"

// Server-side counterpart of components/role-guard.tsx. Same rules: a lower role is sent to its own
// home, a higher role is moved to the equivalent path in its own segment, no session goes to /login.
// The tier is read from the API on every navigation, so promotions/demotions apply immediately.
export async function proxy(req: NextRequest) {
  const { pathname, search } = req.nextUrl
  const token = req.cookies.get(SESSION_COOKIE)?.value
  let user = await verifySessionToken(token)
  const hadCookie = req.cookies.has(SESSION_COOKIE)
  let reason = "expired"
  if (user && token) {
    const lookup = await fetchAccount(token)
    if (lookup.status === "ok") user = { ...user, role: lookup.account.tier }
    else if (lookup.status === "revoked" || lookup.status === "invalid") {
      reason = lookup.status === "revoked" ? "revoked" : "expired"
      user = null
    }
    // "unavailable": keep the last known tier for page routing; every API call is still enforced server-side.
  }

  if (pathname === "/login") {
    if (user) return NextResponse.redirect(new URL(ROLE_HOME[user.role], req.url))
    return NextResponse.next()
  }

  if (!user) {
    const url = new URL("/login", req.url)
    if (hadCookie) url.searchParams.set("reason", reason)
    else url.searchParams.set("next", pathname + search)
    const res = NextResponse.redirect(url)
    if (hadCookie) res.cookies.delete(SESSION_COOKIE)
    return res
  }

  const segment = pathname.split("/")[1] as UserRole
  const segRank = ROLES.indexOf(segment)
  const rank = ROLES.indexOf(user.role)
  if (segRank === -1) return NextResponse.next()
  if (rank < segRank) return NextResponse.redirect(new URL(ROLE_HOME[user.role], req.url))
  if (rank > segRank) return NextResponse.redirect(new URL(pathname.replace(`/${segment}`, `/${user.role}`) + search, req.url))
  return NextResponse.next()
}

export const config = {
  matcher: ["/login", "/user/:path*", "/admin/:path*", "/master/:path*"],
}
