"use client"

import { create } from "zustand"
import { persist } from "zustand/middleware"
import {
  SEED_AUDIT_LOG,
  SEED_DIRECTORY,
  type AuditEntry,
  type DatasetRecord,
  type DirectoryAccount,
  type EngineeringFeature,
  type ModelRecord,
  type UserRole,
} from "./sample-data"
import {
  predictSLRAsync,
  calculateWhatIfAsync,
  fetchFeaturesFromBackend,
  fetchModelsFromBackend,
  fetchDatasetsFromBackend,
  fetchTelemetryFromBackend,
  type ShapExplanation,
  type ShapContribution,
  notifySessionExpired,
} from "./slr-model"
import { parseCsv } from "./csv-stats"

export interface AuthState {
  username: string
  role: UserRole
  /** How the server-issued session was created; role always comes from the server. */
  provider?: "demo" | "microsoft"
}

export interface LoginResult {
  auth: AuthState | null
  error?: "invalid_credentials" | "demo_disabled" | "auth_not_configured" | "network" | "revoked" | "api_unavailable" | "rate_limited"
}

interface PredictionState {
  inputs: Record<string, any>
  derived: Record<string, any>
  predictedSLR: number | null
  confidence: number | null
  confidenceStatus: string
  modelName: string
  conditionSet: string
  metrics: {
    mae: number
    rmse: number
    r2: number
    mape: number
  } | null
  shap: ShapExplanation | null
  isPredicting: boolean
}

interface WhatIfState {
  sliderDeltaPct: Record<string, number>
  simulatedSLR: number | null
  simulatedInputs: Record<string, any>
  deltaSLR: number | null
  top10Contributions: ShapContribution[] | null
  isSimulating: boolean
}

interface TelemetryState {
  status: string
  activeModel: string
  modelLoaded: boolean
  totalTrainingSamples: number
  totalPredictionsServed: number
  mapeBenchmark: string
}

interface AppState {
  hasHydrated: boolean
  setHasHydrated: (v: boolean) => void

  auth: AuthState | null
  /** Username whose data is cached in this browser; a different sign-in clears it. */
  owner: string | null
  /** Reads the httpOnly session cookie via /api/auth/session. */
  loadSession: () => Promise<AuthState | null>
  login: (username: string, password: string) => Promise<LoginResult>
  /** Ends the server session; resolves to where the browser should go next. */
  logout: () => Promise<string>

  features: EngineeringFeature[]
  addFeature: (feature: EngineeringFeature, actor: AuthState) => void
  removeFeature: (id: string, actor: AuthState) => void

  datasets: DatasetRecord[]
  addDataset: (fileName: string, modelFileName: string, csvText: string, actor: AuthState) => void
  removeDataset: (id: string, actor: AuthState) => void

  models: ModelRecord[]
  addModel: (model: Omit<ModelRecord, "id" | "uploadedAt" | "isSelected">, actor: AuthState) => void
  removeModel: (id: string, actor: AuthState) => void
  selectModel: (id: string, actor: AuthState) => Promise<void>

  prediction: PredictionState
  setInput: (featureId: string, value: any) => void
  runPrediction: () => Promise<void>
  seedPredictionInputs: (values: Record<string, any>) => void

  whatIf: WhatIfState
  setSliderDelta: (featureId: string, pct: number) => void
  resetSliders: () => void
  runWhatIfCalculation: () => Promise<void>

  telemetry: TelemetryState | null
  /** Result of the last syncFromBackend round trip (presentation only). */
  backendStatus: "checking" | "online" | "offline"
  syncFromBackend: () => Promise<void>

  auditLog: AuditEntry[]
  logAudit: (entry: Omit<AuditEntry, "id" | "timestamp">) => void

  directory: DirectoryAccount[]
  elevateToAdmin: (username: string) => void
  revokeAccess: (username: string) => void
  provisionAccount: (username: string, role: UserRole) => void

  resetToSampleData: () => void
}

const emptyPrediction: PredictionState = {
  inputs: {},
  derived: {},
  predictedSLR: null,
  confidence: null,
  confidenceStatus: "Unavailable - Model does not produce Bayesian/conformal intervals",
  modelName: "Tuned Random Forest",
  conditionSet: "Load + Pressure (Force-Excluded)",
  metrics: null,
  shap: null,
  isPredicting: false,
}

const emptyWhatIf: WhatIfState = {
  sliderDeltaPct: {},
  simulatedSLR: null,
  simulatedInputs: {},
  deltaSLR: null,
  top10Contributions: null,
  isSimulating: false,
}

function clearedUserData() {
  return {
    prediction: emptyPrediction,
    whatIf: emptyWhatIf,
    datasets: [] as DatasetRecord[],
    models: [] as ModelRecord[],
    features: [] as EngineeringFeature[],
    telemetry: null,
  }
}

function nowIso() {
  return new Date().toISOString()
}

export const useAppStore = create<AppState>()(
  persist(
    (set, get) => ({
      hasHydrated: false,
      setHasHydrated: (v) => set({ hasHydrated: v }),

      auth: null,
      owner: null,
      loadSession: async () => {
        try {
          const res = await fetch("/api/auth/session", { cache: "no-store" })
          const data = res.ok ? await res.json() : null
          const u = data?.user
          const auth: AuthState | null = u ? { username: u.username, role: u.role, provider: u.provider } : null
          if (!auth || get().owner !== auth.username) set(clearedUserData())
          set({ auth, owner: auth?.username ?? null })
          return auth
        } catch {
          set({ auth: null })
          return null
        }
      },
      login: async (username, password) => {
        let res: Response
        try {
          res = await fetch("/api/auth/demo", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, password }),
          })
        } catch {
          return { auth: null, error: "network" }
        }
        const data = await res.json().catch(() => null)
        if (!res.ok || !data?.user) return { auth: null, error: data?.error ?? "invalid_credentials" }
        const authState: AuthState = { username: data.user.username, role: data.user.role, provider: data.user.provider }
        if (get().owner !== authState.username) set(clearedUserData())
        set({ auth: authState, owner: authState.username })
        get().logAudit({
          actor: authState.username,
          role: authState.role,
          action: "Signed In",
          details: `${authState.username} authenticated as ${authState.role}`,
          category: "auth",
        })
        void get().syncFromBackend()
        return { auth: authState }
      },
      logout: async () => {
        let redirect = "/login"
        try {
          const res = await fetch("/api/auth/logout", { method: "POST" })
          const data = await res.json().catch(() => null)
          if (typeof data?.redirect === "string") redirect = data.redirect
        } catch {
          // Cookie removal failed; the session still expires server-side.
        }
        // Do not leave this user's predictions, datasets or registry data in the browser for the next user.
        set({ auth: null, owner: null, ...clearedUserData() })
        return redirect
      },

      features: [],
      addFeature: (feature, actor) => {
        set((s) => ({ features: [...s.features, feature] }))
        get().logAudit({
          actor: actor.username,
          role: actor.role,
          action: "Feature Added",
          details: `Added ${feature.kind} feature '${feature.name}'`,
          category: "feature",
        })
      },
      removeFeature: (id, actor) => {
        const feature = get().features.find((f) => f.id === id)
        set((s) => ({ features: s.features.filter((f) => f.id !== id) }))
        if (feature) {
          get().logAudit({
            actor: actor.username,
            role: actor.role,
            action: "Feature Removed",
            details: `Removed feature '${feature.name}'`,
            category: "feature",
          })
        }
      },

      datasets: [],
      addDataset: (fileName, modelFileName, csvText, actor) => {
        const parsed = parseCsv(csvText)
        const id = `ds-${Date.now()}`
        const record: DatasetRecord = {
          id,
          fileName,
          modelFileName,
          columns: parsed.columns,
          rows: parsed.rows,
          stats: parsed.stats,
          uploadedAt: nowIso(),
        }
        set((s) => ({ datasets: [record, ...s.datasets] }))
        get().logAudit({
          actor: actor.username,
          role: actor.role,
          action: "Dataset Uploaded",
          details: `${fileName} (${parsed.rows.length} rows, ${parsed.columns.length} columns)`,
          category: "dataset",
        })
      },
      removeDataset: (id, actor) => {
        const ds = get().datasets.find((d) => d.id === id)
        set((s) => ({ datasets: s.datasets.filter((d) => d.id !== id) }))
        if (ds) {
          get().logAudit({
            actor: actor.username,
            role: actor.role,
            action: "Dataset Deleted",
            details: `Removed dataset ${ds.fileName}`,
            category: "dataset",
          })
        }
      },

      models: [],
      addModel: (model, actor) => {
        const record: ModelRecord = {
          ...model,
          id: `model-${Date.now()}`,
          isSelected: false,
          uploadedAt: nowIso(),
        }
        set((s) => ({ models: [record, ...s.models] }))
        get().logAudit({
          actor: actor.username,
          role: actor.role,
          action: "Model Uploaded",
          details: `${model.fileName} (${model.algorithm})`,
          category: "model",
        })
      },
      removeModel: (id, actor) => {
        const model = get().models.find((m) => m.id === id)
        set((s) => ({ models: s.models.filter((m) => m.id !== id) }))
        if (model) {
          get().logAudit({
            actor: actor.username,
            role: actor.role,
            action: "Model Deleted",
            details: `Removed model ${model.fileName}`,
            category: "model",
          })
        }
      },
      selectModel: async (id, actor) => {
        const previousId = get().models.find((m) => m.isSelected)?.id
        set((s) => ({ models: s.models.map((m) => ({ ...m, isSelected: m.id === id })) }))
        try {
          const res = await fetch("/api/backend/models/select", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ model_id: id }),
          })
          if (res.status === 401) notifySessionExpired()
          if (!res.ok) {
            // Backend only serves models it can run; revert so the UI never shows a non-served model as active.
            set((s) => ({ models: s.models.map((m) => ({ ...m, isSelected: m.id === previousId })) }))
            console.error("Backend rejected model selection:", await res.text())
            return
          }
        } catch (e) {
          console.error("Failed to set active model on backend:", e)
        }
        const model = get().models.find((m) => m.id === id)
        if (model) {
          get().logAudit({
            actor: actor.username,
            role: actor.role,
            action: "Model Deployed",
            details: `Selected ${model.fileName} for live prediction`,
            category: "model",
          })
        }
      },

      prediction: emptyPrediction,
      setInput: (featureId, value) =>
        set((s) => ({ prediction: { ...s.prediction, inputs: { ...s.prediction.inputs, [featureId]: value } } })),

      runPrediction: async () => {
        const { prediction } = get()
        set((s) => ({ prediction: { ...s.prediction, isPredicting: true } }))
        const result = await predictSLRAsync(prediction.inputs)
        if (result) {
          set((s) => ({
            prediction: {
              ...s.prediction,
              derived: result.derivedFeatures,
              predictedSLR: result.predictedSLR,
              confidence: result.confidence,
              confidenceStatus: result.confidenceStatus,
              modelName: result.modelName,
              conditionSet: result.conditionSet,
              metrics: result.metrics,
              shap: result.shap ?? null,
              isPredicting: false,
            },
          }))
        } else {
          set((s) => ({ prediction: { ...s.prediction, isPredicting: false } }))
        }
      },

      seedPredictionInputs: (values) =>
        set((s) => ({ prediction: { ...s.prediction, inputs: { ...s.prediction.inputs, ...values } } })),

      whatIf: emptyWhatIf,
      setSliderDelta: (featureId, pct) =>
        set((s) => ({ whatIf: { ...s.whatIf, sliderDeltaPct: { ...s.whatIf.sliderDeltaPct, [featureId]: pct } } })),
      resetSliders: () => set({ whatIf: emptyWhatIf }),

      runWhatIfCalculation: async () => {
        const { prediction, whatIf } = get()
        const simulatedInputs: Record<string, any> = { ...prediction.inputs }
        for (const [featureId, pct] of Object.entries(whatIf.sliderDeltaPct)) {
          const base = prediction.inputs[featureId]
          if (base !== null && base !== undefined && typeof base === "number") {
            simulatedInputs[featureId] = Number((base * (1 + pct / 100)).toFixed(2))
          }
        }
        set((s) => ({ whatIf: { ...s.whatIf, isSimulating: true } }))
        const result = await calculateWhatIfAsync(prediction.inputs, simulatedInputs)
        if (result) {
          set({
            whatIf: {
              ...whatIf,
              simulatedInputs,
              simulatedSLR: result.simulatedSLR,
              deltaSLR: result.deltaSLR,
              top10Contributions: result.top10Contributions ?? null,
              isSimulating: false,
            },
          })
        } else {
          set((s) => ({ whatIf: { ...s.whatIf, isSimulating: false } }))
        }
      },

      telemetry: null,
      backendStatus: "checking",
      syncFromBackend: async () => {
        const role = get().auth?.role
        if (!role) return
        set({ backendStatus: "checking" })
        // Datasets (row previews) are Admin/Master data; the API returns 403 for the User role.
        const [featData, modelsData, datasetsData, telData] = await Promise.all([
          fetchFeaturesFromBackend(),
          fetchModelsFromBackend(),
          role === "user" ? Promise.resolve([]) : fetchDatasetsFromBackend(),
          fetchTelemetryFromBackend(),
        ])

        if (featData.features.length > 0) {
          set({ features: featData.features })
          // If inputs empty, seed with real sample record
          const currentInputs = get().prediction.inputs
          if (Object.keys(currentInputs).length === 0 && Object.keys(featData.sampleBaseline).length > 0) {
            set((s) => ({
              prediction: { ...s.prediction, inputs: featData.sampleBaseline },
            }))
          }
        }

        if (modelsData.length > 0) {
          set({ models: modelsData })
        }

        if (datasetsData.length > 0) {
          set({ datasets: datasetsData })
        }

        if (telData) {
          set({
            telemetry: {
              status: telData.status,
              activeModel: telData.active_model,
              modelLoaded: telData.model_loaded,
              totalTrainingSamples: telData.total_training_samples,
              totalPredictionsServed: telData.total_predictions_served,
              mapeBenchmark: telData.mape_benchmark,
            },
          })
        }
        set({ backendStatus: telData ? "online" : "offline" })
      },

      auditLog: SEED_AUDIT_LOG,
      logAudit: (entry) =>
        set((s) => ({
          auditLog: [{ ...entry, id: `audit-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`, timestamp: nowIso() }, ...s.auditLog],
        })),

      directory: SEED_DIRECTORY,
      elevateToAdmin: (username) => {
        set((s) => ({ directory: s.directory.map((d) => (d.username === username ? { ...d, role: "admin" } : d)) }))
        get().logAudit({
          actor: get().auth?.username ?? "master.rpg",
          role: "master",
          action: "Role Elevated",
          details: `Elevated ${username} to Admin`,
          category: "access",
        })
      },
      revokeAccess: (username) => {
        const masters = get().directory.filter((d) => d.role === "master" && d.status === "active")
        const target = get().directory.find((d) => d.username === username)
        if (target?.role === "master" && masters.length <= 1) return
        set((s) => ({ directory: s.directory.map((d) => (d.username === username ? { ...d, status: "revoked" } : d)) }))
        get().logAudit({
          actor: get().auth?.username ?? "master.rpg",
          role: "master",
          action: "Access Revoked",
          details: `Kill-switch triggered for ${username}`,
          category: "access",
        })
      },
      provisionAccount: (username, role) => {
        set((s) => ({
          directory: [
            { username, role, status: "active", lastSeen: nowIso(), sessionToken: `tok_${Math.random().toString(36).slice(2, 6)}` },
            ...s.directory,
          ],
        }))
        get().logAudit({
          actor: get().auth?.username ?? "master.rpg",
          role: "master",
          action: "Account Provisioned",
          details: `Created account ${username} (role: ${role})`,
          category: "provision",
        })
      },

      resetToSampleData: () => {
        get().syncFromBackend()
      },
    }),
    {
      name: "ceat-slr-simulator-store",
      // The session lives in an httpOnly cookie; never trust (or persist) a role from localStorage.
      partialize: ({ auth: _auth, hasHydrated: _h, backendStatus: _b, ...rest }) => rest,
      onRehydrateStorage: () => (state) => {
        if (!state) return
        void state.loadSession().then((auth) => {
          state.setHasHydrated(true)
          if (auth) void state.syncFromBackend()
        })
      },
    },
  ),
)
