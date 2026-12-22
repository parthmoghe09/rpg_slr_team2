// Runs once when the Next.js server starts (dev and production). Brings up the SLR API, which loads the
// persisted production model, so predictions never depend on a separately started process.
export async function register() {
  if (process.env.NEXT_RUNTIME !== "nodejs") return
  if (process.env.NEXT_PHASE === "phase-production-build") return
  const { ensureBackend } = await import("./lib/server/backend-process")
  await ensureBackend()
}
