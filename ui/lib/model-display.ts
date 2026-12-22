// Presentation helpers shared by the views. They only read store/API data; nothing here changes it.

import type { DatasetRecord, ModelRecord } from "./sample-data"

export type ModelServingState = "live" | "selectable" | "not-servable" | "local"

export function liveModel(models: ModelRecord[]): ModelRecord | undefined {
  return models.find((m) => m.isSelected)
}

export function modelName(m: Pick<ModelRecord, "name" | "fileName">): string {
  return m.name ?? fileBaseName(m.fileName)
}

export function fileBaseName(path: string): string {
  const parts = path.split(/[\\/]/)
  return parts[parts.length - 1] || path
}

/**
 * live: currently selected by the API. selectable: the API can serve it if selected.
 * not-servable: registered for reference; the API rejects selection. local: uploaded in this browser only.
 */
export function servingState(m: ModelRecord): ModelServingState {
  if (m.servable === undefined) return m.isSelected ? "live" : "local"
  if (m.isSelected) return "live"
  return m.servable ? "selectable" : "not-servable"
}

export function metricsBasisLabel(m: ModelRecord): string {
  if (m.servable === undefined) return "Generated in browser, not evaluated"
  const basis = m.metricsBasis ?? ""
  if (basis.startsWith("New locked")) return "v2 locked group holdout"
  if (basis.toLowerCase().includes("legacy")) return "Legacy holdout"
  return basis || "Registry metrics"
}

/** Datasets without a task come from the SLR seed list or a browser upload. */
export function isSlrDataset(d: DatasetRecord): boolean {
  return (d.task ?? "SLR") === "SLR"
}

export function isLocalDataset(d: DatasetRecord): boolean {
  // Browser uploads get `ds-${Date.now()}` ids (lib/store.ts addDataset); API datasets use short ids.
  return /^ds-\d{10,}$/.test(d.id)
}

/** Full record count from column statistics (the API only ships 10 preview rows). */
export function datasetRecordCount(d: DatasetRecord): number {
  const counts = Object.values(d.stats ?? {}).map((s) => s.count ?? 0)
  return counts.length ? Math.max(...counts) : d.rows.length
}

const numberFormats = new Map<string, Intl.NumberFormat>()

export function formatNumber(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "n/a"
  const key = String(digits)
  let f = numberFormats.get(key)
  if (!f) {
    f = new Intl.NumberFormat("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })
    numberFormats.set(key, f)
  }
  return f.format(value)
}

export function formatSigned(value: number, digits = 2): string {
  const s = formatNumber(Math.abs(value), digits)
  if (value > 0) return `+${s}`
  if (value < 0) return `−${s}`
  return s
}

const dateFormat = new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", year: "numeric" })
const dateTimeFormat = new Intl.DateTimeFormat("en-GB", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
})

export function formatDate(iso: string | undefined): string {
  if (!iso) return "n/a"
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : dateFormat.format(d)
}

export function formatDateTime(iso: string | undefined): string {
  if (!iso) return "n/a"
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : dateTimeFormat.format(d)
}
