// Client for GET /api/project/models (admin and master): deflection and endurance model history and state.

import { useEffect, useState } from "react"
import { notifySessionExpired } from "./slr-model"

export interface HoldoutMetrics {
  mae: number | null
  rmse: number | null
  r2: number | null
  mape: number | null
  rows: number | null
  sizes: number | null
}

export interface ModelVersion {
  version: string
  date: string
  model: string
  data: string
  holdout: HoldoutMetrics
  status: "live" | "superseded" | "not-released"
  note: string
}

export interface ProjectModel {
  key: "deflection" | "endurance_duration" | "endurance_final_load"
  pane: "deflection" | "endurance"
  title: string
  unit: string
  trainedOn: string
  caveat: string
  baseline: { model: string; holdout: HoldoutMetrics } | null
  versions: ModelVersion[]
  artifact: "verified" | "missing" | "mismatch"
  loaded: boolean
  predictionsServed: number
}

export function useProjectModels() {
  const [models, setModels] = useState<ProjectModel[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    async function load() {
      try {
        const res = await fetch("/api/backend/project/models", { cache: "no-store" })
        if (res.status === 401) notifySessionExpired()
        if (!res.ok) throw new Error("The model history could not be loaded from the API.")
        const body = await res.json()
        if (!cancelled) setModels(body.models)
      } catch (e) {
        if (!cancelled) setError((e as Error).message)
      }
    }
    void load()
    return () => {
      cancelled = true
    }
  }, [])

  return { models, error }
}
