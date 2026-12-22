// Client for the deflection and endurance endpoints, plus the form state of those two panes.
// State is held in memory only, per signed-in user, so inputs survive moving between panes.

import { create } from "zustand"
import { notifySessionExpired } from "./slr-model"

export type PropertyKind = "deflection" | "endurance"
export type InputValue = string | number | null

export interface PropertyField {
  id: string
  label: string
  unit: string
  group: string
  required: boolean
  type: "number" | "select"
  options?: string[]
  min?: number
  max?: number
}

export interface ModelInfo {
  name: string
  holdout: { MAE: number; R2: number; MAPE: number; RMSE: number; rows: number; sizes: number }
}

export interface Contribution {
  id: string
  name: string
  value: number
  input_value: InputValue
}

export interface Shap {
  base_value: number
  contributions: Contribution[]
}

export interface DeflectionResult {
  predicted_deflection_mm: number
  deflection_pct_of_section_height: number
  load_percent: number | null
  shap: Shap
}

export interface EnduranceResult {
  predicted_total_duration_h: number
  predicted_final_stage_load_kg: number
  predicted_final_stage_load_pct: number
  derived_result_95h: "PASS" | "FAIL"
  pass_hours: number
  shap_duration: Shap
  shap_final_load: Shap
}

export interface PropertySchema {
  fields: PropertyField[]
  sizes: string[]
  model: ModelInfo | { duration: ModelInfo; final_load: ModelInfo }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api/backend/property/${path}`, { cache: "no-store", ...init })
  if (res.status === 401) notifySessionExpired()
  const body = await res.json().catch(() => null)
  if (!res.ok) throw new Error(typeof body?.detail === "string" ? body.detail : "Check that the backend is running, then try again.")
  return body as T
}

export const fetchSchema = (kind: PropertyKind) => request<PropertySchema>(`${kind}/schema`)

export const fetchTypical = (kind: PropertyKind, size: string) =>
  request<{ size: string; records: number; inputs: Record<string, InputValue> }>(`${kind}/typical?size=${encodeURIComponent(size)}`)

export const requestPrediction = <T>(kind: PropertyKind, inputs: Record<string, InputValue>) =>
  request<T>(`${kind}/predict`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ inputs }) })

export interface PaneState {
  inputs: Record<string, InputValue>
  /** Tyre size the form was last filled from. */
  size: string
  records: number | null
  result: DeflectionResult | EnduranceResult | null
  /** True once an input changed after `result` was computed. */
  stale: boolean
}

export const EMPTY_PANE: PaneState = { inputs: {}, size: "", records: null, result: null, stale: false }

interface PropertyStore {
  owner: string | null
  panes: Partial<Record<PropertyKind, PaneState>>
  /** Drops cached form data when a different user signs in. */
  claim: (owner: string) => void
  update: (kind: PropertyKind, patch: Partial<PaneState>) => void
}

export const usePropertyStore = create<PropertyStore>()((set) => ({
  owner: null,
  panes: {},
  claim: (owner) => set((s) => (s.owner === owner ? s : { owner, panes: {} })),
  update: (kind, patch) => set((s) => ({ panes: { ...s.panes, [kind]: { ...EMPTY_PANE, ...s.panes[kind], ...patch } } })),
}))
