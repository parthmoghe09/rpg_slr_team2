// Seed data reflecting real repository models and datasets.
// In live execution, these arrays are synchronized with the FastAPI backend.

import type { PostfixToken } from "./postfix"
import { computeColumnStats, type StatSummary } from "./csv-stats"

export type FeatureKind = "independent" | "derived"

export interface EngineeringFeature {
  id: string
  name: string
  unit: string
  kind: FeatureKind
  min?: number
  max?: number
  categories?: string[]
  formula?: PostfixToken[]
  coefficient: number
  sourceDatasetId?: string
}

export interface DatasetRecord {
  id: string
  fileName: string
  modelFileName: string
  columns: string[]
  rows: string[][]
  stats: Record<string, StatSummary>
  uploadedAt: string
  // Lineage fields returned by GET /api/datasets (absent on browser-local uploads, which belong to SLR).
  task?: "SLR" | "Deflection" | "Endurance"
  status?: "current" | "reference" | "source"
  note?: string
  /** Production models trained from this dataset (deflection and endurance; SLR models come from the registry). */
  usedBy?: { name: string; live: boolean }[]
}

export interface ModelHyperparameters {
  [key: string]: string | number
}

export interface ModelMetrics {
  mae: number
  rmse: number
  r2: number
  mape: number
}

export interface ModelRecord {
  id: string
  fileName: string
  datasetId: string
  algorithm: string
  hyperparameters: ModelHyperparameters
  metrics: ModelMetrics
  featureIds: string[]
  isSelected: boolean
  uploadedAt: string
  // Optional registry fields returned by GET /api/models (absent on browser-local uploads).
  name?: string
  status?: string
  servable?: boolean
  conditionSet?: string
  metricsBasis?: string
  cvMetrics?: { mape_mean: number; mape_std: number; basis: string }
  promotedAt?: string
  trainedRows?: number
  holdout?: { rows: number; groups: number }
  targetTransform?: string
}

export type AuditActor = "user.rpg" | "admin.rpg" | "master.rpg" | string

export interface AuditEntry {
  id: string
  timestamp: string
  actor: AuditActor
  role: "user" | "admin" | "master"
  action: string
  details: string
  category: "auth" | "feature" | "dataset" | "model" | "access" | "provision"
}

export type UserRole = "user" | "admin" | "master"

export interface DirectoryAccount {
  username: string
  role: UserRole
  status: "active" | "revoked"
  lastSeen: string
  sessionToken: string
}

// Demo credentials are verified on the server only: lib/auth/demo-accounts.ts.

// ---------------------------------------------------------------------------
// Real Approved Model Features
// ---------------------------------------------------------------------------

export const SEED_FEATURES: EngineeringFeature[] = [
  { id: "outer_dia_(mm)", name: "Outer Diameter", unit: "mm", kind: "independent", min: 748, max: 2089, coefficient: 0.45, sourceDatasetId: "ds-1" },
  { id: "section_width_(mm)", name: "Section Width", unit: "mm", kind: "independent", min: 210, max: 800, coefficient: 0.12, sourceDatasetId: "ds-1" },
  { id: "nsd_(mm)", name: "Non-Skid Depth (NSD)", unit: "mm", kind: "independent", min: 14, max: 65, coefficient: -0.05, sourceDatasetId: "ds-1" },
  { id: "std._inflation_pressure_(dim._report)_psi", name: "Std Inflation Pressure", unit: "psi", kind: "independent", min: 15, max: 120, coefficient: -0.08, sourceDatasetId: "ds-1" },
  { id: "tread_width_(mm)", name: "Tread Width", unit: "mm", kind: "independent", min: 160, max: 750, coefficient: 0.09, sourceDatasetId: "ds-1" },
  { id: "tread_development", name: "Tread Development", unit: "mm", kind: "independent", min: 180, max: 820, coefficient: 0.04, sourceDatasetId: "ds-1" },
  { id: "shoulder_dia_(mm)", name: "Shoulder Diameter", unit: "mm", kind: "independent", min: 600, max: 1950, coefficient: 0.15, sourceDatasetId: "ds-1" },
  { id: "qty_plies", name: "Quantity Plies", unit: "count", kind: "independent", min: 2, max: 28, coefficient: -0.02, sourceDatasetId: "ds-1" },
  { id: "qty_breakers", name: "Quantity Breakers", unit: "count", kind: "independent", min: 0, max: 6, coefficient: 0.01, sourceDatasetId: "ds-1" },
  { id: "rim_width", name: "Rim Width", unit: "in", kind: "independent", min: 6.5, max: 27, coefficient: 0.8, sourceDatasetId: "ds-1" },
  { id: "rim_height", name: "Rim Height", unit: "in", kind: "independent", min: 15, max: 54, coefficient: 2.5, sourceDatasetId: "ds-1" },
  { id: "ply_epi_numeric", name: "Ply EPI (Numeric)", unit: "epi", kind: "independent", min: 10, max: 40, coefficient: -0.01, sourceDatasetId: "ds-1" },
  { id: "load_percent", name: "Load Percentage", unit: "%", kind: "independent", min: 20, max: 150, coefficient: -0.18, sourceDatasetId: "ds-1" },
  { id: "pressure_psi", name: "Inflation Pressure", unit: "psi", kind: "independent", min: 10, max: 130, coefficient: 0.14, sourceDatasetId: "ds-1" },
  { id: "ply_material", name: "Ply Material", unit: "code", kind: "independent", categories: ["NYLON", "POLYESTER", "STEEL", "RAYON"], coefficient: 0.0, sourceDatasetId: "ds-1" },
  { id: "ply_epi", name: "Ply EPI", unit: "epi", kind: "independent", categories: ["12,6", "14,8", "16,10", "18,12"], coefficient: 0.0, sourceDatasetId: "ds-1" },
  { id: "rim_code", name: "Rim Code", unit: "code", kind: "independent", categories: ["AG", "DW", "TW", "W"], coefficient: 0.0, sourceDatasetId: "ds-1" },
  { id: "tyre_size", name: "Tyre Size", unit: "spec", kind: "independent", categories: ["16.9-28", "18.4-30", "12.4-24", "480/80R42"], coefficient: 0.0, sourceDatasetId: "ds-1" },
  {
    id: "unloaded_radius",
    name: "Unloaded Radius",
    unit: "mm",
    kind: "derived",
    coefficient: 0.5,
    formula: [
      { type: "feature", featureId: "outer_dia_(mm)", label: "Outer Diameter" },
      { type: "constant", value: 2.0 },
      { type: "operator", op: "÷" },
    ],
  },
  {
    id: "od_section_width_ratio",
    name: "OD / Section Width Ratio",
    unit: "ratio",
    kind: "derived",
    coefficient: 1.2,
    formula: [
      { type: "feature", featureId: "outer_dia_(mm)", label: "Outer Diameter" },
      { type: "feature", featureId: "section_width_(mm)", label: "Section Width" },
      { type: "operator", op: "÷" },
    ],
  },
]

// ---------------------------------------------------------------------------
// Actual Repository Datasets
// ---------------------------------------------------------------------------

export const SEED_DATASETS: DatasetRecord[] = [
  {
    id: "ds-1",
    fileName: "slr_cleaned.csv",
    modelFileName: "Cleaned Tyre Dataset",
    columns: ["outer_dia_(mm)", "section_width_(mm)", "nsd_(mm)", "std._inflation_pressure_(dim._report)_psi", "tread_width_(mm)", "tread_development", "shoulder_dia_(mm)", "qty_plies", "qty_breakers", "rim_width", "rim_height", "ply_epi", "ply_material", "rim_code", "tyre_size", "load_percent", "pressure_psi", "slr_mm"],
    rows: [],
    stats: {},
    uploadedAt: "2026-09-18T14:30:00.000Z",
  },
  {
    id: "ds-2",
    fileName: "slr_feature_engineered.csv",
    modelFileName: "Feature Engineered Dataset",
    columns: ["outer_dia_(mm)", "section_width_(mm)", "nsd_(mm)", "std._inflation_pressure_(dim._report)_psi", "tread_width_(mm)", "tread_development", "shoulder_dia_(mm)", "qty_plies", "qty_breakers", "rim_width", "rim_height", "ply_epi_numeric", "unloaded_radius", "od_section_width_ratio", "tread_width_section_width_ratio", "shoulder_dia_od_ratio", "rim_width_section_width_ratio", "rim_height_od_ratio", "tread_development_od_ratio", "nsd_tread_width_ratio", "nsd_section_width_ratio", "nsd_od_ratio", "ply_reinforcement_index", "breaker_to_ply_ratio", "load_percent", "pressure_psi", "slr_mm"],
    rows: [],
    stats: {},
    uploadedAt: "2026-09-19T10:15:00.000Z",
  },
  {
    id: "ds-3",
    fileName: "CEAT_Tyre_Data_raw.csv",
    modelFileName: "Raw Tyre Dataset",
    columns: ["TYRE SIZE", "PLY MATERIAL", "PLY EPI", "QTY PLIES", "QTY BREAKERS", "RIM CODE", "RIM WIDTH", "OUTER DIA (mm)", "SECTION WIDTH", "NSD", "STD. INFLATION PRESSURE (DIM. REPORT)", "TREAD WIDTH", "TREAD DEVELOPMENT", "SHOULDER DIA", "RIM HEIGHT", "LOAD %", "PRESSURE (PSI)", "SLR"],
    rows: [],
    stats: {},
    uploadedAt: "2026-09-15T09:00:00.000Z",
  },
]

// ---------------------------------------------------------------------------
// Actual Repository Models
// ---------------------------------------------------------------------------

export const SEED_MODELS: ModelRecord[] = [
  {
    id: "model-tuned-rf",
    fileName: "slr_tuned_rf_pipeline.pkl",
    datasetId: "ds-1",
    algorithm: "RandomForestRegressor",
    hyperparameters: { n_estimators: 400, max_depth: 18, min_samples_split: 3, min_samples_leaf: 1, max_features: 0.8, random_state: 42 },
    metrics: { mae: 16.0355, rmse: 23.4085, r2: 0.9872, mape: 3.2913 },
    featureIds: [
      "outer_dia_(mm)", "section_width_(mm)", "nsd_(mm)", "std._inflation_pressure_(dim._report)_psi",
      "tread_width_(mm)", "tread_development", "shoulder_dia_(mm)", "qty_plies", "qty_breakers",
      "rim_width", "rim_height", "ply_epi_numeric", "unloaded_radius", "od_section_width_ratio",
      "tread_width_section_width_ratio", "shoulder_dia_od_ratio", "rim_width_section_width_ratio",
      "rim_height_od_ratio", "tread_development_od_ratio", "nsd_tread_width_ratio",
      "nsd_section_width_ratio", "nsd_od_ratio", "ply_reinforcement_index", "breaker_to_ply_ratio",
      "load_percent", "pressure_psi", "tyre_size", "ply_material", "rim_code"
    ],
    isSelected: false,
    uploadedAt: "2026-09-20T23:46:00.000Z",
  },
  {
    id: "model-v2-candidate-20261005_000314",
    fileName: "slr_v2_candidate.pkl",
    datasetId: "ds-1",
    algorithm: "ExtraTreesRegressor | target T2 | features F3",
    hyperparameters: { n_estimators: 500, max_features: 0.8, min_samples_leaf: 1, min_samples_split: 2, max_depth: "None", bootstrap: "False", random_state: 42 },
    metrics: { mae: 12.3291, rmse: 18.8456, r2: 0.9857, mape: 2.1494 },
    featureIds: [
      "outer_dia_(mm)", "section_width_(mm)", "nsd_(mm)", "std._inflation_pressure_(dim._report)_psi",
      "tread_width_(mm)", "tread_development", "shoulder_dia_(mm)", "qty_plies", "qty_breakers",
      "rim_width", "rim_height", "ply_epi_numeric", "unloaded_radius", "od_section_width_ratio",
      "tread_width_section_width_ratio", "shoulder_dia_od_ratio", "rim_width_section_width_ratio",
      "rim_height_od_ratio", "tread_development_od_ratio", "nsd_tread_width_ratio",
      "nsd_section_width_ratio", "nsd_od_ratio", "ply_reinforcement_index", "breaker_to_ply_ratio",
      "load_percent", "pressure_psi", "nominal_width_mm", "aspect_series", "nominal_rim_dia_in",
      "rim_dia_mm", "section_height_mm", "measured_aspect_ratio", "relative_inflation",
      "cord_dtex", "carcass_strength_index", "ply_material", "rim_code", "flexion_class", "construction"
    ],
    isSelected: true,
    uploadedAt: "2026-10-04T18:46:04.000Z",
  },
]

// ---------------------------------------------------------------------------
// Audit log
// ---------------------------------------------------------------------------

export const SEED_AUDIT_LOG: AuditEntry[] = [
  { id: "a1", timestamp: "2026-09-20T23:46:00Z", actor: "admin.rpg", role: "admin", action: "Model Deployed", details: "Selected slr_tuned_rf_pipeline.pkl for live prediction", category: "model" },
  { id: "a2", timestamp: "2026-09-18T14:30:00Z", actor: "admin.rpg", role: "admin", action: "Dataset Uploaded", details: "slr_cleaned.csv (3103 rows)", category: "dataset" },
  { id: "a3", timestamp: "2026-10-04T18:46:04Z", actor: "master.rpg", role: "master", action: "Model Evaluated", details: "Registered model-v2-candidate-20261005_000314 (2.15% holdout MAPE)", category: "model" },
  { id: "a4", timestamp: "2026-10-05T22:50:31Z", actor: "master.rpg", role: "master", action: "Model Deployed", details: "Promoted ExtraTrees SLR v2 (model-v2-candidate-20261005_000314) to live prediction", category: "model" },
]

// ---------------------------------------------------------------------------
// User directory (Master Dashboard)
// ---------------------------------------------------------------------------

export const SEED_DIRECTORY: DirectoryAccount[] = [
  { username: "user.rpg", role: "user", status: "active", lastSeen: "2026-10-05T10:00:00Z", sessionToken: "tok_9f2a" },
  { username: "admin.rpg", role: "admin", status: "active", lastSeen: "2026-10-05T10:15:00Z", sessionToken: "tok_e831" },
  { username: "master.rpg", role: "master", status: "active", lastSeen: "2026-10-05T10:30:00Z", sessionToken: "tok_a001" },
]
