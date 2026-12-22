"use client"

import { useCallback, useEffect, useState } from "react"
import { ChevronDown, CircleCheck, CircleX, Gauge, Loader2, RotateCcw, Sigma, Timer, TriangleAlert } from "lucide-react"
import { toast } from "sonner"
import { SiteHeader } from "@/components/site-header"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { FeatureContributionChart } from "@/components/feature-contribution-chart"
import { useAppStore } from "@/lib/store"
import { formatNumber } from "@/lib/model-display"
import {
  EMPTY_PANE,
  fetchSchema,
  fetchTypical,
  requestPrediction,
  usePropertyStore,
  type DeflectionResult,
  type EnduranceResult,
  type InputValue,
  type ModelInfo,
  type PropertyField,
  type PropertyKind,
  type PropertySchema,
  type Shap,
} from "@/lib/property-model"
import { cn } from "@/lib/utils"

const COPY = {
  deflection: {
    title: "Deflection Prediction",
    description: "Vertical tyre deflection under load",
    action: "Predict deflection",
  },
  endurance: {
    title: "Endurance Prediction",
    description: "Total test duration and final stage load",
    action: "Predict endurance",
  },
} as const

const GROUP_ORDER = [
  "Essential inputs",
  "Tyre specification",
  "Test conditions",
  "Tyre as tested",
  "Construction and materials",
  "Cut-section layout",
]

const isFilled = (v: InputValue | undefined) => v !== undefined && v !== null && v !== ""

function Field({ f, value, onChange }: { f: PropertyField; value: InputValue | undefined; onChange: (v: InputValue) => void }) {
  const id = f.id.replace(/[^a-zA-Z0-9]+/g, "-")
  const outOfRange = f.type === "number" && typeof value === "number" && f.min !== undefined && (value < f.min || value > f.max!)
  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <Label htmlFor={id} className="flex items-baseline justify-between gap-2 text-xs font-medium">
        <span className="truncate" title={f.label}>
          {f.label}
        </span>
        {f.unit && <span className="shrink-0 font-mono text-[11px] font-normal text-muted-foreground">{f.unit}</span>}
      </Label>
      {f.type === "select" ? (
        <Select value={isFilled(value) ? String(value) : ""} onValueChange={(v) => onChange(v)}>
          <SelectTrigger id={id} className="w-full font-mono">
            <SelectValue placeholder={f.required ? "Select" : "Not set"} />
          </SelectTrigger>
          <SelectContent className="max-h-60">
            {f.options!.map((o) => (
              <SelectItem key={o} value={o} className="font-mono">
                {o}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      ) : (
        <Input
          id={id}
          type="number"
          inputMode="decimal"
          className="font-mono tabular-nums"
          placeholder={f.required ? "Required" : "Not set"}
          value={value ?? ""}
          onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))}
        />
      )}
      {f.type === "number" && f.min !== undefined && (
        <p className="flex items-center gap-1 font-mono text-[11px] text-muted-foreground">
          {outOfRange && <TriangleAlert aria-hidden className="size-3 shrink-0 text-accent" />}
          <span className={cn(outOfRange && "text-foreground")}>
            {outOfRange ? "Outside data range" : "Data range"} {f.min} to {f.max}
          </span>
        </p>
      )}
    </div>
  )
}

function Evaluation({ model, unit }: { model: ModelInfo; unit: string }) {
  const h = model.holdout
  return (
    <div className="flex flex-col gap-2 border-t pt-3">
      <dl className="grid grid-cols-4 gap-2">
        {[
          { label: "MAPE", value: `${formatNumber(h.MAPE, 1)}%` },
          { label: `MAE (${unit})`, value: formatNumber(h.MAE, h.MAE >= 100 ? 0 : 2) },
          { label: `RMSE (${unit})`, value: formatNumber(h.RMSE, h.RMSE >= 100 ? 0 : 2) },
          { label: "R²", value: formatNumber(h.R2, 3) },
        ].map((m) => (
          <div key={m.label} className="flex min-w-0 flex-col gap-0.5">
            <dt className="text-[11px] text-muted-foreground">{m.label}</dt>
            <dd className="truncate font-mono text-sm font-medium text-foreground tabular-nums">{m.value}</dd>
          </div>
        ))}
      </dl>
      <p className="text-[11px] leading-snug text-muted-foreground">
        {model.name}, tested on {h.rows} held-out rows from {h.sizes} tyre sizes. Not an error bound for this prediction.
      </p>
    </div>
  )
}

function Metric({ label, value, unit, note }: { label: string; value: string; unit: string; note?: string }) {
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <span className="text-xs font-medium text-muted-foreground">{label}</span>
      <span key={value} className="animate-value-in font-mono text-4xl leading-none font-semibold tracking-[-0.02em] text-foreground tabular-nums">
        {value}
        <span className="ml-1.5 text-base font-medium text-muted-foreground">{unit}</span>
      </span>
      {note && <span className="text-xs text-muted-foreground">{note}</span>}
    </div>
  )
}

function Contributions({ shap, unit, subject }: { shap: Shap; unit: string; subject: string }) {
  return (
    <div className="flex flex-col gap-3">
      <FeatureContributionChart data={shap.contributions.slice(0, 10)} unit={unit} subject={subject} />
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t pt-3 text-xs text-muted-foreground">
        <div className="flex items-center gap-4">
          <span className="flex items-center gap-1.5">
            <span aria-hidden className="size-2.5 rounded-[2px] bg-data-up" />
            Raises (+)
          </span>
          <span className="flex items-center gap-1.5">
            <span aria-hidden className="size-2.5 rounded-[2px] bg-data-down" />
            Lowers ({"−"})
          </span>
        </div>
        <span className="font-mono text-[11px] tabular-nums">
          Base value {formatNumber(shap.base_value, 1)} {unit}
        </span>
      </div>
    </div>
  )
}

export function PropertyPredictionView({ kind }: { kind: PropertyKind }) {
  const copy = COPY[kind]
  const username = useAppStore((s) => s.auth?.username ?? "")
  const claim = usePropertyStore((s) => s.claim)
  const update = usePropertyStore((s) => s.update)
  const pane = usePropertyStore((s) => s.panes[kind]) ?? EMPTY_PANE
  const [schema, setSchema] = useState<PropertySchema | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [explain, setExplain] = useState<"duration" | "load">("duration")

  useEffect(() => claim(username), [claim, username])

  const load = useCallback(() => {
    setLoadError(null)
    fetchSchema(kind)
      .then(setSchema)
      .catch((e: Error) => setLoadError(e.message))
  }, [kind])
  useEffect(load, [load])

  const fields = schema?.fields ?? []
  const groups = GROUP_ORDER.map((title) => ({ title, fields: fields.filter((f) => f.group === title) })).filter((g) => g.fields.length)
  const missing = fields.filter((f) => f.required && !isFilled(pane.inputs[f.id]))

  const setValue = (id: string, v: InputValue) => update(kind, { inputs: { ...pane.inputs, [id]: v }, stale: pane.result !== null })

  async function fillFromSize(size: string) {
    try {
      const t = await fetchTypical(kind, size)
      update(kind, { inputs: t.inputs, size, records: t.records, stale: pane.result !== null })
    } catch (e) {
      toast.error("Could not load that tyre size", { description: (e as Error).message })
    }
  }

  async function handlePredict() {
    setBusy(true)
    try {
      const inputs = kind === "deflection" && pane.size ? { ...pane.inputs, _size: pane.size } : pane.inputs
      const result = await requestPrediction<DeflectionResult | EnduranceResult>(kind, inputs)
      update(kind, { result, stale: false })
    } catch (e) {
      toast.error("Prediction failed", { description: (e as Error).message })
    } finally {
      setBusy(false)
    }
  }

  const deflection = kind === "deflection" ? (pane.result as DeflectionResult | null) : null
  const endurance = kind === "endurance" ? (pane.result as EnduranceResult | null) : null
  const single = schema && kind === "deflection" ? (schema.model as ModelInfo) : null
  const pair = schema && kind === "endurance" ? (schema.model as { duration: ModelInfo; final_load: ModelInfo }) : null
  const uncertain = endurance !== null && endurance.predicted_total_duration_h >= 80 && endurance.predicted_total_duration_h < endurance.pass_hours

  return (
    <div className="flex flex-1 flex-col">
      <SiteHeader title={copy.title} description={copy.description} showServingStatus={false} />
      <div className="mx-auto flex w-full max-w-[1600px] flex-1 flex-col gap-5 p-4 md:p-6">
        {loadError && (
          <div role="alert" className="flex flex-wrap items-center gap-3 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm">
            <TriangleAlert aria-hidden className="size-4 text-destructive" />
            <span className="flex-1">{loadError}</span>
            <Button size="sm" variant="outline" onClick={load}>
              Retry
            </Button>
          </div>
        )}

        <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
          <Card className="min-w-0">
            <CardHeader className="border-b pb-4">
              <CardTitle>Engineering features</CardTitle>
              <CardDescription>
                Only the essential inputs are required. Leave a parameter blank if it does not apply to the tyre or is not known.
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-5">
              {!schema && !loadError && (
                <p role="status" className="flex items-center justify-center gap-2 py-6 text-sm text-muted-foreground">
                  <Loader2 aria-hidden className="size-4 animate-spin" />
                  Loading the model. The first load takes a few seconds.
                </p>
              )}

              {schema && (
                <div className="flex flex-col gap-1.5 rounded-lg border border-border bg-sunken p-3">
                  <Label htmlFor="start-size" className="text-xs font-medium">
                    Start from a tyre size (optional)
                  </Label>
                  <Select value={pane.size} onValueChange={(v) => fillFromSize(String(v))}>
                    <SelectTrigger id="start-size" className="w-full bg-card font-mono sm:w-64">
                      <SelectValue placeholder="Choose a size" />
                    </SelectTrigger>
                    <SelectContent className="max-h-72">
                      {schema.sizes.map((s) => (
                        <SelectItem key={s} value={s} className="font-mono">
                          {s}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <p className="text-[11px] text-muted-foreground">
                    {pane.records
                      ? `Filled with typical values from ${pane.records} records of ${pane.size}. Check and edit them for your design.`
                      : "Fills the form with typical values from the test records, which you can then edit."}
                  </p>
                </div>
              )}

              {groups.map((group) => {
                const filled = group.fields.filter((f) => isFilled(pane.inputs[f.id])).length
                return (
                  <details key={group.title} open={group.title === "Essential inputs"} className="group min-w-0">
                    <summary className="flex cursor-pointer list-none items-center gap-3 rounded-sm text-xs font-semibold text-foreground outline-none focus-visible:ring-3 focus-visible:ring-ring/40 [&::-webkit-details-marker]:hidden">
                      <ChevronDown aria-hidden className="size-3.5 -rotate-90 transition-transform duration-200 ease-snap group-open:rotate-0" />
                      {group.title}
                      <span aria-hidden className="h-px flex-1 bg-border" />
                      <span className="font-mono text-[11px] font-normal text-muted-foreground">
                        {filled}/{group.fields.length} filled
                      </span>
                    </summary>
                    <div className="grid grid-cols-1 gap-x-4 gap-y-3.5 pt-3 sm:grid-cols-2 xl:grid-cols-3">
                      {group.fields.map((f) => (
                        <Field key={f.id} f={f} value={pane.inputs[f.id]} onChange={(v) => setValue(f.id, v)} />
                      ))}
                    </div>
                  </details>
                )
              })}
            </CardContent>
            <CardFooter className="flex flex-wrap items-center gap-2">
              <Button onClick={handlePredict} disabled={!schema || missing.length > 0 || busy} className="min-w-32">
                {busy ? <Loader2 className="size-4 animate-spin" /> : kind === "deflection" ? <Gauge className="size-4" /> : <Timer className="size-4" />}
                {busy ? "Predicting..." : copy.action}
              </Button>
              <Button variant="outline" onClick={() => update(kind, EMPTY_PANE)} disabled={busy}>
                <RotateCcw className="size-4" />
                Reset
              </Button>
              {schema && missing.length > 0 && (
                <span className="text-xs text-muted-foreground">Still needed: {missing.map((f) => f.label).join(", ")}.</span>
              )}
            </CardFooter>
          </Card>

          <div className="flex min-w-0 flex-col gap-5">
            <Card aria-live="polite" aria-busy={busy}>
              <CardHeader>
                <CardTitle>Predicted output</CardTitle>
                <CardDescription>AI estimate for the inputs on the left.</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                {pane.stale && (
                  <p className="flex items-start gap-2 rounded-md border border-accent/50 bg-accent/10 px-3 py-2 text-xs text-foreground">
                    <TriangleAlert aria-hidden className="mt-px size-3.5 shrink-0 text-accent" />
                    Inputs changed since this result. Predict again to update it.
                  </p>
                )}

                {kind === "deflection" && (
                  <>
                    <div className="rounded-lg border border-border bg-sunken px-4 py-3.5">
                      {deflection ? (
                        <Metric
                          label="Deflection"
                          value={deflection.predicted_deflection_mm.toFixed(2)}
                          unit="mm"
                          note={`${deflection.deflection_pct_of_section_height}% of section height${
                            deflection.load_percent === null ? "" : `, at ${deflection.load_percent}% of rated load`
                          }`}
                        />
                      ) : (
                        <span className="text-sm text-muted-foreground">Awaiting prediction</span>
                      )}
                    </div>
                    {single && <Evaluation model={single} unit="mm" />}
                  </>
                )}

                {kind === "endurance" && (
                  <>
                    <div className="flex flex-col gap-3 rounded-lg border border-border bg-sunken px-4 py-3.5">
                      {endurance ? (
                        <>
                          <div className="flex flex-wrap items-start justify-between gap-3">
                            <Metric label="Total duration" value={endurance.predicted_total_duration_h.toFixed(1)} unit="h" />
                            <span
                              className={cn(
                                "flex items-center gap-1.5 rounded-md border px-2 py-1 text-xs font-semibold",
                                endurance.derived_result_95h === "PASS"
                                  ? "border-primary/40 bg-primary/10 text-foreground"
                                  : "border-destructive/40 bg-destructive/10 text-foreground",
                              )}
                            >
                              {endurance.derived_result_95h === "PASS" ? (
                                <CircleCheck aria-hidden className="size-3.5 text-primary" />
                              ) : (
                                <CircleX aria-hidden className="size-3.5 text-destructive" />
                              )}
                              {endurance.derived_result_95h} at {endurance.pass_hours} h
                            </span>
                          </div>
                        </>
                      ) : (
                        <span className="text-sm text-muted-foreground">Awaiting prediction</span>
                      )}
                    </div>
                    {uncertain && (
                      <p className="flex items-start gap-2 rounded-md border border-accent/50 bg-accent/10 px-3 py-2 text-xs text-foreground">
                        <TriangleAlert aria-hidden className="mt-px size-3.5 shrink-0 text-accent" />
                        Predictions between 80 and 95 h are uncertain. Many tyres that pass are predicted in this band.
                      </p>
                    )}
                    {pair && <Evaluation model={pair.duration} unit="h" />}

                    <div className="rounded-lg border border-border bg-sunken px-4 py-3.5">
                      {endurance ? (
                        <Metric
                          label="Final stage load"
                          value={endurance.predicted_final_stage_load_kg.toFixed(0)}
                          unit="kg"
                          note={`${endurance.predicted_final_stage_load_pct}% of rated load`}
                        />
                      ) : (
                        <span className="text-sm text-muted-foreground">Final stage load: awaiting prediction</span>
                      )}
                    </div>
                    {pair && <Evaluation model={pair.final_load} unit="kg" />}
                  </>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Feature-wise contribution</CardTitle>
                <CardDescription>TreeSHAP contributions for this prediction, top 10 by size.</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-3">
                {endurance && (
                  <div role="group" aria-label="Explain which prediction" className="flex gap-2">
                    {(["duration", "load"] as const).map((k) => (
                      <Button key={k} size="sm" variant={explain === k ? "secondary" : "ghost"} aria-pressed={explain === k} onClick={() => setExplain(k)}>
                        {k === "duration" ? "Duration (h)" : "Final load (kg)"}
                      </Button>
                    ))}
                  </div>
                )}
                {deflection && <Contributions shap={deflection.shap} unit="mm" subject="deflection" />}
                {endurance &&
                  (explain === "duration" ? (
                    <Contributions shap={endurance.shap_duration} unit="h" subject="total duration" />
                  ) : (
                    <Contributions shap={endurance.shap_final_load} unit="kg" subject="final stage load" />
                  ))}
                {!pane.result && (
                  <div className="flex h-[200px] flex-col items-center justify-center gap-3 rounded-lg border border-dashed border-border p-6 text-center">
                    <div className="rounded-md bg-muted p-2.5">
                      <Sigma aria-hidden className="size-5 text-muted-foreground" />
                    </div>
                    <p className="max-w-xs text-xs text-muted-foreground">Run a prediction to see which parameters push the result up or down.</p>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </div>
  )
}
