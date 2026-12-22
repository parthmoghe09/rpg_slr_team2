import { NextResponse, type NextRequest } from "next/server"
import { apiBaseUrl } from "@/lib/auth/backend"
import { noStore } from "@/lib/auth/http"

export const dynamic = "force-dynamic"

// Public health for load balancers / uptime checks. Liveness (default): 200 while the web app runs.
// Readiness (?ready=1): 200 only when the SLR API is reachable and its validated production model is loaded.
// Reports booleans only: no paths, versions, hostnames or error text.
export async function GET(req: NextRequest) {
  let api = false
  let model = false
  try {
    const res = await fetch(`${apiBaseUrl()}/api/health`, { cache: "no-store", signal: AbortSignal.timeout(2000) })
    if (res.ok) {
      api = true
      model = Boolean(((await res.json()) as { model_loaded?: boolean }).model_loaded)
    }
  } catch {
    // API unreachable
  }
  const readiness = req.nextUrl.searchParams.has("ready")
  const ready = api && model
  return NextResponse.json(
    { app: "ok", api: api ? "ok" : "unreachable", model: model ? "loaded" : "not_loaded", ready },
    { status: readiness && !ready ? 503 : 200, headers: noStore },
  )
}
