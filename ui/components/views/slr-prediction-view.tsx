"use client"

import { useState } from "react"
import { ChevronDown, Gauge, Info, Loader2, RotateCcw, Sigma, TriangleAlert } from "lucide-react"
import { toast } from "sonner"
import { SiteHeader } from "@/components/site-header"
import { Card, CardContent, CardDescription, CardHeader, CardTitle, CardFooter } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { ManageFeaturesSheet } from "@/components/manage-features-sheet"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { useAppStore } from "@/lib/store"
import type { EngineeringFeature, UserRole } from "@/lib/sample-data"
import { formatPostfixExpression } from "@/lib/postfix"
import { FeatureContributionChart } from "@/components/feature-contribution-chart"
import { formatNumber, formatSigned, liveModel, metricsBasisLabel, modelName } from "@/lib/model-display"
import { cn } from "@/lib/utils"

// Visual grouping of the independent inputs. Ids not listed here fall into "Other parameters",
// so features added through Manage Features still render.
const INPUT_GROUPS: { title: string; ids: string[] }[] = [
  { title: "Tyre specification", ids: ["tyre_size", "ply_material", "ply_epi", "rim_code"] },
  {
    title: "Geometry",
    ids: ["outer_dia_(mm)", "section_width_(mm)", "tread_width_(mm)", "tread_development", "shoulder_dia_(mm)", "nsd_(mm)"],
  },
  { title: "Construction and rim", ids: ["qty_plies", "qty_breakers", "rim_width", "rim_height"] },
  { title: "Inflation and load", ids: ["std._inflation_pressure_(dim._report)_psi", "pressure_psi", "load_percent"] },
]

const HIDDEN_UNITS = new Set(["code", "spec"])

function groupFeatures(features: EngineeringFeature[]) {
  const known = new Set(INPUT_GROUPS.flatMap((g) => g.ids))
  const groups = INPUT_GROUPS.map((g) => ({
    title: g.title,
    features: features.filter((f) => g.ids.includes(f.id)),
  }))
  const other = features.filter((f) => !known.has(f.id))
  if (other.length) groups.push({ title: "Other parameters", features: other })
  return groups.filter((g) => g.features.length > 0)
}

function isFilled(v: unknown) {
  return v !== undefined && v !== null && v !== ""
}

function FieldLabel({ f }: { f: EngineeringFeature }) {
  return (
    <Label htmlFor={f.id} className="flex items-baseline justify-between gap-2 text-xs font-medium">
      <span className="truncate">{f.name}</span>
      {!HIDDEN_UNITS.has(f.unit) && <span className="font-mono text-[11px] font-normal text-muted-foreground">{f.unit}</span>}
    </Label>
  )
}

export function SlrPredictionView({ role }: { role: UserRole }) {
  const features = useAppStore((s) => s.features)
  const prediction = useAppStore((s) => s.prediction)
  const models = useAppStore((s) => s.models)
  const setInput = useAppStore((s) => s.setInput)
  const runPrediction = useAppStore((s) => s.runPrediction)
  const [showAllContributions, setShowAllContributions] = useState(false)

  const independentFeatures = features.filter((f) => f.kind === "independent")
  const derivedFeatures = features.filter((f) => f.kind === "derived")
  const isAdmin = role === "admin" || role === "master"

  const allFilled = independentFeatures.every(
    (f) => prediction.inputs[f.id] !== undefined && prediction.inputs[f.id] !== null && prediction.inputs[f.id] !== "",
  )
  const emptyCount = independentFeatures.filter((f) => !isFilled(prediction.inputs[f.id])).length

  const live = liveModel(models)
  const liveName = live ? modelName(live) : null
  const hasResult = prediction.predictedSLR !== null
  // Model that produced the shown result (from the response); may differ from the live model after a switch.
  const resultModel = models.find((m) => modelName(m) === prediction.modelName)
  const resultIsStale = hasResult && liveName !== null && prediction.modelName !== liveName

  function handleReset() {
    for (const f of independentFeatures) setInput(f.id, null)
  }

  async function handlePredict() {
    const before = useAppStore.getState().prediction.derived
    await runPrediction()
    // runPrediction leaves state untouched on failure; surface that instead of failing silently.
    if (useAppStore.getState().prediction.derived === before) {
      toast.error("Prediction failed", {
        description: "The SLR API did not return a result. Check that the backend is running, then try again.",
      })
    }
  }

  const unloadedRadius = typeof prediction.derived["unloaded_radius"] === "number" ? prediction.derived["unloaded_radius"] : null
  const deflection = hasResult && unloadedRadius !== null ? unloadedRadius - (prediction.predictedSLR as number) : null
  const slrFraction = hasResult && unloadedRadius ? Math.min(1, Math.max(0, (prediction.predictedSLR as number) / unloadedRadius)) : 0

  const contributions = prediction.shap?.contributions ?? []
  const shapSum = contributions.reduce((acc, c) => acc + c.value, 0)

  return (
    <div className="flex flex-1 flex-col">
      <SiteHeader title="SLR Prediction" description="AI-driven Static Loaded Radius estimation" />
      <div className="mx-auto flex w-full max-w-[1600px] flex-1 flex-col gap-5 p-4 md:p-6">
        {isAdmin && (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-muted-foreground">
              Configure the engineering features used to drive the prediction model.
            </p>
            <ManageFeaturesSheet />
          </div>
        )}

        <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
          {/* Inputs */}
          <div className="flex min-w-0 flex-col gap-5">
            <Card className="flex flex-col">
              <CardHeader className="border-b pb-4">
                <CardTitle>Engineering features</CardTitle>
                <CardDescription>Enter measured input values for each independent feature.</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-1 flex-col gap-6">
                {independentFeatures.length === 0 && (
                  <p className="py-6 text-center text-sm text-muted-foreground">
                    No input features loaded yet. They are read from the SLR API when it is reachable.
                  </p>
                )}
                {groupFeatures(independentFeatures).map((group) => (
                  <fieldset key={group.title} className="flex min-w-0 flex-col gap-3">
                    <legend className="mb-3 flex w-full items-center gap-3 text-xs font-semibold text-foreground">
                      {group.title}
                      <span aria-hidden className="h-px flex-1 bg-border" />
                    </legend>
                    <div className="grid grid-cols-1 gap-x-4 gap-y-3.5 sm:grid-cols-2 xl:grid-cols-3">
                      {group.features.map((f) => {
                        const isCategorical = Array.isArray(f.categories) && f.categories.length > 0
                        const currentValue = prediction.inputs[f.id]

                        if (isCategorical) {
                          return (
                            <div key={f.id} className="flex min-w-0 flex-col gap-1.5">
                              <FieldLabel f={f} />
                              <Select
                                value={currentValue !== undefined && currentValue !== null ? String(currentValue) : ""}
                                onValueChange={(val) => setInput(f.id, val)}
                              >
                                <SelectTrigger id={f.id} className="w-full font-mono">
                                  <SelectValue placeholder={`Select ${f.name}`} />
                                </SelectTrigger>
                                <SelectContent className="max-h-60">
                                  {f.categories!.map((cat) => (
                                    <SelectItem key={cat} value={cat} className="font-mono">
                                      {cat}
                                    </SelectItem>
                                  ))}
                                </SelectContent>
                              </Select>
                            </div>
                          )
                        }

                        const hasRange = f.min !== undefined && f.max !== undefined
                        const outOfRange =
                          hasRange && typeof currentValue === "number" && (currentValue < f.min! || currentValue > f.max!)
                        return (
                          <div key={f.id} className="flex min-w-0 flex-col gap-1.5">
                            <FieldLabel f={f} />
                            <Input
                              id={f.id}
                              type="number"
                              inputMode="decimal"
                              className="font-mono tabular-nums"
                              placeholder="Enter value"
                              aria-describedby={hasRange ? `${f.id}-range` : undefined}
                              value={currentValue ?? ""}
                              onChange={(e) => setInput(f.id, e.target.value === "" ? null : Number(e.target.value))}
                            />
                            {hasRange && (
                              <p id={`${f.id}-range`} className="flex items-center gap-1 font-mono text-[11px] text-muted-foreground">
                                {outOfRange && <TriangleAlert aria-hidden className="size-3 shrink-0 text-accent" />}
                                <span className={cn(outOfRange && "text-foreground")}>
                                  {outOfRange ? "Outside data range" : "Data range"} {f.min} to {f.max}
                                </span>
                              </p>
                            )}
                          </div>
                        )
                      })}
                    </div>
                  </fieldset>
                ))}
              </CardContent>
              <CardFooter className="flex flex-wrap items-center gap-2">
                <Button onClick={handlePredict} disabled={!allFilled || prediction.isPredicting} className="min-w-32">
                  {prediction.isPredicting ? <Loader2 className="size-4 animate-spin" /> : <Gauge className="size-4" />}
                  {prediction.isPredicting ? "Predicting..." : "Predict SLR"}
                </Button>
                <Button variant="outline" onClick={handleReset} disabled={prediction.isPredicting}>
                  <RotateCcw className="size-4" />
                  Reset
                </Button>
                {!allFilled && (
                  <span className="text-xs text-muted-foreground">
                    Fill in all engineering features to run a prediction ({emptyCount} empty).
                  </span>
                )}
              </CardFooter>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Derived features</CardTitle>
                <CardDescription>Computed by the API from the inputs above. Read only; focus a row for its formula.</CardDescription>
              </CardHeader>
              <CardContent>
                {derivedFeatures.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No derived features configured.</p>
                ) : (
                  <dl className="grid grid-cols-1 gap-x-8 sm:grid-cols-2">
                    {derivedFeatures.map((f) => {
                      const v = prediction.derived[f.id]
                      return (
                        <Tooltip key={f.id}>
                          <TooltipTrigger asChild>
                            <div
                              tabIndex={0}
                              className="flex min-w-0 items-baseline justify-between gap-3 border-b border-dashed border-border py-2 outline-none focus-visible:rounded-sm focus-visible:ring-3 focus-visible:ring-ring/40"
                            >
                              <dt className="flex min-w-0 items-center gap-1.5 text-xs text-muted-foreground">
                                <Sigma aria-hidden className="size-3 shrink-0" />
                                <span className="truncate">{f.name}</span>
                              </dt>
                              <dd className="shrink-0 font-mono text-xs text-foreground tabular-nums">
                                {v === undefined || v === null ? (
                                  <span className="text-muted-foreground">not computed</span>
                                ) : typeof v === "number" ? (
                                  v.toFixed(3)
                                ) : (
                                  String(v)
                                )}
                              </dd>
                            </div>
                          </TooltipTrigger>
                          <TooltipContent className="font-mono">
                            {f.formula ? formatPostfixExpression(f.formula) : "No formula"}
                          </TooltipContent>
                        </Tooltip>
                      )
                    })}
                  </dl>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Result */}
          <div className="flex min-w-0 flex-col gap-5 lg:sticky lg:top-[4.75rem]">
            <Card aria-live="polite" aria-busy={prediction.isPredicting}>
              <CardHeader>
                <CardTitle>Predicted SLR output</CardTitle>
                <CardDescription>
                  {hasResult
                    ? `${prediction.modelName}, ${prediction.conditionSet}`
                    : liveName
                      ? `Will be predicted by ${liveName}.`
                      : "AI-estimated static loaded radius."}
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                <div
                  className={cn(
                    "flex items-end justify-between gap-4 rounded-lg border border-border bg-sunken px-4 py-3.5 transition-opacity duration-200",
                    prediction.isPredicting && hasResult && "opacity-60",
                  )}
                >
                  <div className="flex min-w-0 flex-col gap-1">
                    <span className="text-xs font-medium text-muted-foreground">Static loaded radius</span>
                    {hasResult ? (
                      <span
                        key={prediction.predictedSLR}
                        className="animate-value-in font-mono text-4xl leading-none font-semibold tracking-[-0.02em] text-foreground tabular-nums"
                      >
                        {(prediction.predictedSLR as number).toFixed(2)}
                        <span className="ml-1.5 text-base font-medium text-muted-foreground">mm</span>
                      </span>
                    ) : (
                      <span className="py-1.5 text-sm text-muted-foreground">Awaiting prediction</span>
                    )}
                  </div>
                  <div className="flex shrink-0 flex-col items-end gap-1 text-right">
                    <span className="text-xs font-medium text-muted-foreground">Confidence</span>
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <span tabIndex={0} className="inline-flex items-center gap-1 rounded-sm text-xs text-muted-foreground outline-none focus-visible:ring-3 focus-visible:ring-ring/40">
                          Not available
                          <Info aria-hidden className="size-3" />
                        </span>
                      </TooltipTrigger>
                      <TooltipContent side="left">{prediction.confidenceStatus}</TooltipContent>
                    </Tooltip>
                  </div>
                </div>

                {prediction.isPredicting && (
                  <p role="status" className="flex items-center gap-2 text-xs text-muted-foreground">
                    <Loader2 aria-hidden className="size-3.5 animate-spin" />
                    Running inference{liveName ? ` with ${liveName}` : ""}...
                  </p>
                )}

                {resultIsStale && !prediction.isPredicting && (
                  <p className="flex items-start gap-2 rounded-md border border-accent/50 bg-accent/10 px-3 py-2 text-xs text-foreground">
                    <TriangleAlert aria-hidden className="mt-px size-3.5 shrink-0 text-accent" />
                    This result came from {prediction.modelName}. The live model is now {liveName}; run the prediction again to update it.
                  </p>
                )}

                {hasResult && unloadedRadius !== null && deflection !== null && (
                  <div className="flex flex-col gap-2">
                    <div className="flex items-baseline justify-between text-xs">
                      <span className="text-muted-foreground">Loaded vs unloaded radius</span>
                      <span className="font-mono text-muted-foreground tabular-nums">R0 {unloadedRadius.toFixed(2)} mm</span>
                    </div>
                    <div className="relative h-2.5 overflow-hidden rounded-sm bg-accent" aria-hidden>
                      <div
                        className="absolute inset-y-0 left-0 w-full origin-left bg-primary transition-transform duration-300 ease-snap"
                        style={{ transform: `scaleX(${slrFraction})` }}
                      />
                    </div>
                    <dl className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 text-xs">
                      <div className="flex items-center gap-1.5 whitespace-nowrap">
                        <span aria-hidden className="size-2 rounded-[2px] bg-primary" />
                        <dt className="text-muted-foreground">Loaded radius</dt>
                        <dd className="font-mono text-foreground tabular-nums">{formatNumber(prediction.predictedSLR)} mm</dd>
                      </div>
                      <div className="flex items-center gap-1.5 whitespace-nowrap">
                        <span aria-hidden className="size-2 rounded-[2px] bg-accent" />
                        <dt className="text-muted-foreground">Deflection</dt>
                        <dd className="font-mono text-foreground tabular-nums">
                          {formatNumber(deflection)} mm ({formatNumber((deflection / unloadedRadius) * 100, 1)}%)
                        </dd>
                      </div>
                    </dl>
                    <p className="text-[11px] text-muted-foreground">
                      Deflection is R0 (outer diameter / 2) minus the predicted SLR.
                    </p>
                  </div>
                )}

                {hasResult && prediction.metrics && (
                  <div className="flex flex-col gap-2 border-t pt-3">
                    <dl className="grid grid-cols-4 gap-2">
                      {[
                        { label: "MAPE", value: `${formatNumber(prediction.metrics.mape)}%` },
                        { label: "MAE", value: `${formatNumber(prediction.metrics.mae)} mm` },
                        { label: "RMSE", value: `${formatNumber(prediction.metrics.rmse)} mm` },
                        { label: "R²", value: formatNumber(prediction.metrics.r2, 3) },
                      ].map((m) => (
                        <div key={m.label} className="flex min-w-0 flex-col gap-0.5">
                          <dt className="text-[11px] text-muted-foreground">{m.label}</dt>
                          <dd className="truncate font-mono text-sm font-medium text-foreground tabular-nums">{m.value}</dd>
                        </div>
                      ))}
                    </dl>
                    <p className="text-[11px] leading-snug text-muted-foreground">
                      Model evaluation on the {resultModel ? metricsBasisLabel(resultModel).toLowerCase() : "registry test set"}
                      {resultModel?.holdout ? ` (${resultModel.holdout.rows} rows, ${resultModel.holdout.groups} tyre groups)` : ""}. Not
                      an error bound for this prediction.
                    </p>
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex flex-col gap-1">
                    <CardTitle>Feature-wise contribution</CardTitle>
                    <CardDescription>TreeSHAP contributions in mm for this prediction, top 10 by size.</CardDescription>
                  </div>
                  {prediction.shap && (
                    <div className="shrink-0 text-right text-xs text-muted-foreground">
                      Base value
                      <div className="font-mono font-medium text-foreground tabular-nums">
                        {prediction.shap.base_value_mm.toFixed(2)} mm
                      </div>
                    </div>
                  )}
                </div>
              </CardHeader>
              <CardContent>
                {prediction.shap && contributions.length > 0 ? (
                  <div className={cn("flex flex-col gap-3 transition-opacity duration-200", prediction.isPredicting && "opacity-60")}>
                    <FeatureContributionChart
                      data={[...contributions]
                        .sort((a, b) => Math.abs(b.value) - Math.abs(a.value))
                        .slice(0, 10)
                        .map((c) => ({
                          id: c.id,
                          name: c.name || c.id,
                          value: c.value,
                        }))}
                    />
                    <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t pt-3 text-xs text-muted-foreground">
                      <div className="flex items-center gap-4">
                        <span className="flex items-center gap-1.5">
                          <span aria-hidden className="size-2.5 rounded-[2px] bg-data-up" />
                          Raises SLR (+)
                        </span>
                        <span className="flex items-center gap-1.5">
                          <span aria-hidden className="size-2.5 rounded-[2px] bg-data-down" />
                          Lowers SLR ({"−"})
                        </span>
                      </div>
                      <span className="font-mono text-[11px] tabular-nums">
                        Base {prediction.shap.base_value_mm.toFixed(1)} + {"Σ"} SHAP {shapSum.toFixed(1)} ={" "}
                        {prediction.predictedSLR?.toFixed(1)} mm
                      </span>
                    </div>
                    <Button
                      variant="ghost"
                      size="sm"
                      className="w-fit"
                      aria-expanded={showAllContributions}
                      aria-controls="all-contributions"
                      onClick={() => setShowAllContributions((v) => !v)}
                    >
                      <ChevronDown
                        aria-hidden
                        className={cn("transition-transform duration-200 ease-snap", showAllContributions && "rotate-180")}
                      />
                      {showAllContributions ? "Hide" : "Show"} all {contributions.length} contributions
                    </Button>
                    {showAllContributions && (
                      <div id="all-contributions" className="animate-reveal max-h-80 overflow-auto rounded-md border">
                        <Table>
                          <TableHeader className="sticky top-0 bg-card">
                            <TableRow>
                              <TableHead>Feature</TableHead>
                              <TableHead className="text-right">Input</TableHead>
                              <TableHead className="text-right">Contribution (mm)</TableHead>
                            </TableRow>
                          </TableHeader>
                          <TableBody>
                            {contributions.map((c) => (
                              <TableRow key={c.id}>
                                <TableCell className="text-xs">{c.name || c.id}</TableCell>
                                <TableCell className="text-right font-mono text-xs text-muted-foreground tabular-nums">
                                  {c.input_value === null || c.input_value === undefined ? "n/a" : String(c.input_value)}
                                </TableCell>
                                <TableCell className="text-right font-mono text-xs tabular-nums">{formatSigned(c.value, 3)}</TableCell>
                              </TableRow>
                            ))}
                          </TableBody>
                        </Table>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="flex h-[240px] flex-col items-center justify-center gap-3 rounded-lg border border-dashed border-border p-6 text-center">
                    <div className="rounded-md bg-muted p-2.5">
                      {prediction.isPredicting ? (
                        <Loader2 aria-hidden className="size-5 animate-spin text-muted-foreground" />
                      ) : (
                        <Sigma aria-hidden className="size-5 text-muted-foreground" />
                      )}
                    </div>
                    <div className="flex flex-col gap-1">
                      <p className="text-sm font-semibold text-foreground">
                        {prediction.isPredicting ? "Calculating SHAP contributions..." : "No SHAP contributions yet"}
                      </p>
                      <p className="max-w-xs text-xs text-muted-foreground">
                        {prediction.isPredicting
                          ? "Generating local TreeSHAP explanations for the current prediction."
                          : `Run a prediction to see which parameters push the SLR up or down${liveName ? ` in ${liveName}` : ""}.`}
                      </p>
                    </div>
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
