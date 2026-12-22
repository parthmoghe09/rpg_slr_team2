/**
 * Real SLR prediction client.
 * Dispatches inference requests to the authoritative FastAPI backend.
 * Zero mock or fake simulation formulas.
 */

import type { DatasetRecord, EngineeringFeature } from "./sample-data"
import type { PostfixToken } from "./postfix"
import type { StatSummary } from "./csv-stats"

export interface ShapContribution {
  id: string
  name: string
  value: number
  input_value?: any
  direction: "higher" | "lower"
}

export interface ShapExplanation {
  base_value_mm: number
  contributions: ShapContribution[]
  status: string
}

export interface PredictionResult {
  predictedSLR: number
  confidence: number | null
  confidenceStatus: string
  derivedFeatures: Record<string, any>
  modelName: string
  conditionSet: string
  metrics: {
    mae: number
    rmse: number
    r2: number
    mape: number
  }
  shap?: ShapExplanation
}

export interface WhatIfResult {
  baselineSLR: number
  simulatedSLR: number
  deltaSLR: number
  modelName: string
  top10Contributions?: ShapContribution[]
}

const BACKEND_URL = typeof window !== "undefined" ? "/api/backend" : "http://127.0.0.1:8000/api"

/** The API rejected the session (expired or signed out elsewhere): go back to sign-in once. */
export function notifySessionExpired() {
  if (typeof window === "undefined" || window.location.pathname === "/login") return
  window.location.assign("/login?reason=expired")
}

function checkAuth(res: Response) {
  if (res.status === 401) notifySessionExpired()
}

/**
 * Adapter ensuring features returned from backend conform strictly to EngineeringFeature
 * with formula as PostfixToken[].
 */
function adaptBackendFeature(f: any): EngineeringFeature {
  let tokens: PostfixToken[] | undefined = undefined

  if (Array.isArray(f.formula)) {
    tokens = f.formula.map((item: any) => {
      if (item.type === "feature") {
        return { type: "feature", featureId: item.featureId, label: item.label }
      }
      if (item.type === "constant") {
        return { type: "constant", value: Number(item.value) }
      }
      return { type: "operator", op: item.op }
    })
  }

  return {
    id: f.id,
    name: f.name,
    unit: f.unit,
    kind: f.kind === "derived" ? "derived" : "independent",
    min: f.min !== undefined && f.min !== null ? Number(f.min) : undefined,
    max: f.max !== undefined && f.max !== null ? Number(f.max) : undefined,
    categories: Array.isArray(f.categories) ? f.categories.map(String) : undefined,
    formula: tokens,
    coefficient: f.coefficient ?? 0.05,
    sourceDatasetId: f.sourceDatasetId,
  }
}

export async function fetchFeaturesFromBackend(): Promise<{ features: EngineeringFeature[]; sampleBaseline: Record<string, any> }> {
  try {
    const res = await fetch(`${BACKEND_URL}/features`)
    checkAuth(res)
    if (!res.ok) throw new Error(`Backend error: ${res.statusText}`)
    const data = await res.json()
    const features: EngineeringFeature[] = (data.features || []).map(adaptBackendFeature)
    return {
      features,
      sampleBaseline: data.sample_baseline,
    }
  } catch (err) {
    console.error("Failed to fetch features from backend:", err)
    return { features: [], sampleBaseline: {} }
  }
}

export async function fetchModelsFromBackend(): Promise<any[]> {
  try {
    const res = await fetch(`${BACKEND_URL}/models`)
    checkAuth(res)
    if (!res.ok) throw new Error(`Backend error: ${res.statusText}`)
    return await res.json()
  } catch (err) {
    console.error("Failed to fetch models from backend:", err)
    return []
  }
}

/**
 * Adapter ensuring dataset statistics from backend adhere strictly to the StatSummary schema.
 */
function adaptBackendDataset(d: any): DatasetRecord {
  const adaptedStats: Record<string, StatSummary> = {}
  if (d.stats && typeof d.stats === "object") {
    for (const [col, s] of Object.entries<any>(d.stats)) {
      let distinctArray: { value: string; count: number }[] = []
      if (Array.isArray(s.distinct)) {
        distinctArray = s.distinct.map((item: any) => ({
          value: String(item.value ?? ""),
          count: Number(item.count ?? 0),
        }))
      } else if (typeof s.distinct === "number") {
        distinctArray = []
      }

      adaptedStats[col] = {
        count: Number(s.count ?? 0),
        numericCount: Number(s.numericCount ?? 0),
        min: s.min !== null && s.min !== undefined ? Number(s.min) : null,
        max: s.max !== null && s.max !== undefined ? Number(s.max) : null,
        mean: s.mean !== null && s.mean !== undefined ? Number(s.mean) : null,
        q1: s.q1 !== null && s.q1 !== undefined ? Number(s.q1) : null,
        q2: s.q2 !== null && s.q2 !== undefined ? Number(s.q2) : null,
        q3: s.q3 !== null && s.q3 !== undefined ? Number(s.q3) : null,
        mode: s.mode !== null && s.mode !== undefined ? String(s.mode) : null,
        stddev: s.stddev !== null && s.stddev !== undefined ? Number(s.stddev) : null,
        variance: s.variance !== null && s.variance !== undefined ? Number(s.variance) : null,
        distinct: distinctArray,
      }
    }
  }

  return {
    id: d.id,
    fileName: d.fileName,
    modelFileName: d.modelFileName,
    columns: Array.isArray(d.columns) ? d.columns : [],
    rows: Array.isArray(d.rows) ? d.rows : [],
    stats: adaptedStats,
    uploadedAt: d.uploadedAt,
    task: d.task ?? undefined,
    status: d.status ?? undefined,
    note: d.note ?? undefined,
    usedBy: d.usedBy ?? undefined,
  }
}

export async function fetchDatasetsFromBackend(): Promise<DatasetRecord[]> {
  try {
    const res = await fetch(`${BACKEND_URL}/datasets`)
    checkAuth(res)
    if (!res.ok) throw new Error(`Backend error: ${res.statusText}`)
    const data = await res.json()
    return Array.isArray(data) ? data.map(adaptBackendDataset) : []
  } catch (err) {
    console.error("Failed to fetch datasets from backend:", err)
    return []
  }
}

export async function fetchTelemetryFromBackend(): Promise<any> {
  try {
    const res = await fetch(`${BACKEND_URL}/telemetry`)
    checkAuth(res)
    if (!res.ok) throw new Error(`Backend error: ${res.statusText}`)
    return await res.json()
  } catch (err) {
    console.error("Failed to fetch telemetry from backend:", err)
    return null
  }
}

export async function predictSLRAsync(inputs: Record<string, any>): Promise<PredictionResult | null> {
  try {
    const res = await fetch(`${BACKEND_URL}/predict`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ inputs }),
    })
    checkAuth(res)
    if (!res.ok) throw new Error(`Inference failed: ${res.statusText}`)
    const data = await res.json()
    return {
      predictedSLR: data.predicted_slr_mm,
      confidence: data.confidence,
      confidenceStatus: data.confidence_status,
      derivedFeatures: data.derived_features,
      modelName: data.model_name,
      conditionSet: data.condition_set,
      metrics: data.metrics,
      shap: data.shap,
    }
  } catch (err) {
    console.error("predictSLRAsync error:", err)
    return null
  }
}

export async function calculateWhatIfAsync(
  baselineInputs: Record<string, any>,
  simulatedInputs: Record<string, any>,
): Promise<WhatIfResult | null> {
  try {
    const res = await fetch(`${BACKEND_URL}/what-if`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        baseline_inputs: baselineInputs,
        simulated_inputs: simulatedInputs,
      }),
    })
    checkAuth(res)
    if (!res.ok) throw new Error(`What-If failed: ${res.statusText}`)
    const data = await res.json()
    return {
      baselineSLR: data.baseline_slr_mm,
      simulatedSLR: data.simulated_slr_mm,
      deltaSLR: data.delta_slr_mm,
      modelName: data.model_name,
      top10Contributions: data.top_10_contributions,
    }
  } catch (err) {
    console.error("calculateWhatIfAsync error:", err)
    return null
  }
}
