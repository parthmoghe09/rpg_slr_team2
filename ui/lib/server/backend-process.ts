// Starts the SLR API (FastAPI + in-process model inference) as part of the Next.js server lifecycle, so
// `npm run dev` / `npm start` is the only command needed. The API loads the persisted production model
// on its own startup. If an API is already listening (e.g. a supervised deployment), nothing is spawned.
//
//   SLR_API_AUTOSTART=false   disable (when the API is run by systemd, a container, IIS, ...)
//   SLR_PYTHON                Python interpreter (default: <project>/.venv python)
//   SLR_API_INTERNAL_URL      API address (default http://127.0.0.1:8000)

import { spawn, type ChildProcess } from "node:child_process"
import { existsSync } from "node:fs"
import path from "node:path"
import { apiBaseUrl } from "../auth/backend"

const state = globalThis as typeof globalThis & {
  __slrApi?: { child: ChildProcess | null; starting: Promise<void> | null; restarts: number[]; stopping: boolean }
}

async function health(): Promise<{ ok: boolean; modelLoaded: boolean } | null> {
  try {
    const res = await fetch(`${apiBaseUrl()}/api/health`, { cache: "no-store", signal: AbortSignal.timeout(1500) })
    if (!res.ok) return null
    const b = (await res.json()) as { model_loaded?: boolean }
    return { ok: true, modelLoaded: Boolean(b.model_loaded) }
  } catch {
    return null
  }
}

function pythonPath(projectRoot: string): string {
  if (process.env.SLR_PYTHON) return process.env.SLR_PYTHON
  const venv = process.platform === "win32"
    ? path.join(projectRoot, ".venv", "Scripts", "python.exe")
    : path.join(projectRoot, ".venv", "bin", "python")
  return existsSync(venv) ? venv : process.platform === "win32" ? "python" : "python3"
}

async function start(): Promise<void> {
  if (await health()) {
    // Another process (a supervisor, or a previous app instance) already serves the API on this port.
    console.log("[slr-api] already running at", apiBaseUrl())
    return
  }
  spawnApi()
  await waitReady()
}

function spawnApi(): void {
  const url = new URL(apiBaseUrl())
  const projectRoot = path.resolve(process.cwd(), "..")
  const python = pythonPath(projectRoot)
  const child = spawn(
    python,
    ["-m", "uvicorn", "src.api.main:app", "--host", url.hostname, "--port", url.port || "8000"],
    { cwd: projectRoot, env: process.env, stdio: ["ignore", "inherit", "inherit"], windowsHide: true },
  )
  state.__slrApi!.child = child
  child.on("error", (e) => console.error(`[slr-api] could not start ${python}: ${e.message}`))
  child.on("exit", (code) => {
    const st = state.__slrApi!
    st.child = null
    if (st.stopping) return
    console.error(`[slr-api] exited with code ${code}`)
    // Crash recovery: restart with backoff, at most 5 times per 10 minutes, unless the port is now
    // served by another process (e.g. a second app instance won the bind).
    const now = Date.now()
    st.restarts = st.restarts.filter((t) => now - t < 10 * 60 * 1000)
    if (st.restarts.length >= 5) {
      console.error("[slr-api] restarted 5 times in 10 minutes; giving up. Check the API log.")
      return
    }
    st.restarts.push(now)
    setTimeout(async () => {
      if (!(await health())) spawnApi()
    }, 2000 * st.restarts.length)
  })
}

// Stop the API with the Next.js server (Ctrl+C / normal shutdown).
function stopApi() {
  const st = state.__slrApi
  if (!st) return
  st.stopping = true
  if (st.child && st.child.exitCode === null) st.child.kill()
}

async function waitReady(): Promise<void> {
  // Bounded wait for the API and its model so the first prediction does not race startup.
  for (let i = 0; i < 120; i++) {
    const h = await health()
    if (h) {
      console.log(h.modelLoaded ? "[slr-api] ready, production model loaded" : "[slr-api] running but the production model is NOT loaded; see API log")
      return
    }
    await new Promise((r) => setTimeout(r, 500))
  }
  console.error("[slr-api] did not become ready within 60 s")
}

export function ensureBackend(): Promise<void> {
  if (process.env.SLR_API_AUTOSTART === "false") return Promise.resolve()
  if (!state.__slrApi) {
    state.__slrApi = { child: null, starting: null, restarts: [], stopping: false }
    process.once("exit", stopApi)
  }
  state.__slrApi.starting ??= start().catch((e) => console.error("[slr-api] autostart failed:", e))
  return state.__slrApi.starting
}
