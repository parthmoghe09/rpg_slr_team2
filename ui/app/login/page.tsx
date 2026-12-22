"use client"

import { useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import { CircleDot, KeyRound, Loader2, TriangleAlert } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Card, CardContent } from "@/components/ui/card"
import { useAppStore } from "@/lib/store"
import type { UserRole } from "@/lib/sample-data"

const ROLE_HOME: Record<UserRole, string> = {
  user: "/user/slr-prediction",
  admin: "/admin/slr-prediction",
  master: "/master/slr-prediction",
}

const MESSAGES: Record<string, string> = {
  expired: "Your session has ended. Sign in again to continue.",
  revoked: "Access for this account has been revoked by a Master Admin.",
  sso_not_configured: "Microsoft sign-in is not configured on this server.",
  sso_denied: "Microsoft sign-in was cancelled or your account is not assigned to this application.",
  sso_no_role: "Your Microsoft account signed in, but it has no role in the SLR Simulator. Ask an administrator for access.",
  sso_expired: "The Microsoft sign-in took too long. Please try again.",
  sso_not_assigned: "Your Microsoft account is not assigned to the SLR Simulator. Ask an administrator for access.",
  sso_failed: "Microsoft sign-in could not be completed. Please try again.",
}

const LOGIN_ERRORS: Record<string, string> = {
  invalid_credentials: "Invalid username or password.",
  demo_disabled: "Demo sign-in is disabled on this server.",
  auth_not_configured: "Sign-in is not configured on this server (SLR_SESSION_SECRET is missing).",
  network: "Could not reach the sign-in service. Please try again.",
  revoked: "Access for this account has been revoked by a Master Admin.",
  rate_limited: "Too many failed attempts. Wait a few minutes and try again.",
  api_unavailable: "The SLR API is not reachable, so your access tier cannot be checked. Try again shortly.",
}

interface Methods {
  demo: boolean
  microsoft: boolean
}

export default function LoginPage() {
  const router = useRouter()
  const login = useAppStore((s) => s.login)
  const auth = useAppStore((s) => s.auth)
  const hasHydrated = useAppStore((s) => s.hasHydrated)

  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [methods, setMethods] = useState<Methods | null>(null)

  useEffect(() => {
    if (hasHydrated && auth) {
      router.replace(ROLE_HOME[auth.role])
    }
  }, [hasHydrated, auth, router])

  useEffect(() => {
    const q = new URLSearchParams(window.location.search)
    const key = q.get("error") ?? q.get("reason")
    if (key) setNotice(MESSAGES[key] ?? MESSAGES.sso_failed)
    fetch("/api/auth/session", { cache: "no-store" })
      .then((r) => r.json())
      .then((d) => setMethods(d.methods ?? { demo: false, microsoft: false }))
      .catch(() => setMethods({ demo: false, microsoft: false }))
  }, [])

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    setLoading(true)
    const result = await login(username.trim(), password)
    setLoading(false)
    if (!result.auth) {
      setError(LOGIN_ERRORS[result.error ?? "invalid_credentials"])
      return
    }
    const next = new URLSearchParams(window.location.search).get("next")
    const home = ROLE_HOME[result.auth.role]
    router.replace(next && next.startsWith(`/${result.auth.role}/`) ? next : home)
  }

  return (
    <main
      id="main-content"
      className="grid min-h-dvh bg-background lg:grid-cols-[minmax(0,1fr)_minmax(420px,520px)]"
    >
      <section
        aria-hidden
        className="relative hidden flex-col justify-between overflow-hidden bg-[var(--ceat-blue)] p-10 text-white lg:flex"
      >
        <div className="flex items-center gap-3">
          <div className="flex size-10 items-center justify-center rounded-md bg-white/10 ring-1 ring-white/20">
            <CircleDot className="size-5 text-[var(--ceat-orange)]" />
          </div>
          <span className="text-sm font-semibold tracking-[-0.01em]">CEAT SLR Simulator</span>
        </div>
        <div className="flex max-w-md flex-col gap-4">
          <span className="h-1 w-12 rounded-sm bg-[var(--ceat-orange)]" />
          <p className="text-3xl leading-tight font-semibold tracking-[-0.02em]">
            Static loaded radius prediction for tyre engineering.
          </p>
          <p className="text-sm leading-relaxed text-white/75">
            Predict SLR from specification and test conditions, explain each prediction, and test what-if changes.
          </p>
        </div>
        <p className="font-mono text-[11px] text-white/60">AI-Driven Static Loaded Radius Prediction</p>
      </section>

      <div className="flex items-center justify-center px-4 py-10">
        <div className="flex w-full max-w-sm flex-col gap-6">
          <div className="flex flex-col items-center gap-2 text-center lg:items-start lg:text-left">
            <div className="flex size-11 items-center justify-center rounded-md bg-[var(--ceat-blue)] text-white ring-1 ring-white/20 lg:hidden">
              <CircleDot className="size-5 text-[var(--ceat-orange)]" />
            </div>
            <div>
              <h1 className="text-xl font-semibold tracking-[-0.01em] text-foreground">Sign in</h1>
              <p className="text-sm text-muted-foreground">Enter your credentials to access the platform.</p>
            </div>
          </div>

          {notice && (
            <p role="status" className="flex items-start gap-2 rounded-md border border-accent/50 bg-accent/10 px-3 py-2 text-xs text-foreground">
              <TriangleAlert aria-hidden className="mt-px size-3.5 shrink-0 text-accent" />
              {notice}
            </p>
          )}

          {methods?.microsoft && (
            <Card>
              <CardContent className="flex flex-col gap-3">
                <div className="flex flex-col gap-0.5">
                  <h2 className="text-sm font-semibold">CEAT corporate account</h2>
                  <p className="text-xs text-muted-foreground">Single sign-on with Microsoft Entra ID.</p>
                </div>
                <Button className="w-full" onClick={() => window.location.assign("/api/auth/microsoft/login")}>
                  <KeyRound className="size-4" />
                  Sign in with Microsoft
                </Button>
              </CardContent>
            </Card>
          )}

          {methods?.demo && (
            <Card>
              <CardContent className="flex flex-col gap-4">
                <div className="flex flex-col gap-0.5">
                  <h2 className="text-sm font-semibold">Demo account</h2>
                  <p className="text-xs text-muted-foreground">
                    For development and demonstrations only. Not a CEAT corporate login.
                  </p>
                </div>
                <form onSubmit={handleSubmit} className="flex flex-col gap-4">
                  <div className="flex flex-col gap-2">
                    <Label htmlFor="username">Username</Label>
                    <Input
                      id="username"
                      autoComplete="username"
                      placeholder="e.g. user.rpg"
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      required
                      aria-invalid={error ? true : undefined}
                      aria-describedby={error ? "login-error" : undefined}
                    />
                  </div>
                  <div className="flex flex-col gap-2">
                    <Label htmlFor="password">Password</Label>
                    <Input
                      id="password"
                      type="password"
                      autoComplete="current-password"
                      placeholder="••••••••"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      required
                      aria-invalid={error ? true : undefined}
                      aria-describedby={error ? "login-error" : undefined}
                    />
                  </div>
                  {error && (
                    <p id="login-error" role="alert" className="text-sm text-destructive">
                      {error}
                    </p>
                  )}
                  <Button type="submit" variant={methods.microsoft ? "outline" : "default"} className="w-full" disabled={loading}>
                    {loading && <Loader2 className="size-4 animate-spin" />}
                    Sign in with demo account
                  </Button>
                </form>
              </CardContent>
            </Card>
          )}

          {methods && !methods.demo && !methods.microsoft && (
            <p role="alert" className="text-sm text-destructive">
              No sign-in method is enabled on this server. Configure Microsoft Entra ID or enable demo sign-in.
            </p>
          )}
          {!methods && (
            <p role="status" className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 aria-hidden className="size-4 animate-spin" />
              Loading sign-in options
            </p>
          )}

          <p className="text-center text-xs text-muted-foreground lg:text-left">
            Access is granted per role by your SLR Simulator administrator.
          </p>
        </div>
      </div>
    </main>
  )
}
