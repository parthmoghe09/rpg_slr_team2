"use client"

import { useMemo } from "react"
import { useRouter } from "next/navigation"
import { Calculator, FileSearch, Gauge, Loader2, RotateCcw, TriangleAlert } from "lucide-react"
import { toast } from "sonner"
import { SiteHeader } from "@/components/site-header"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Slider } from "@/components/ui/slider"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { BaselineVsSimulationChart } from "@/components/baseline-vs-simulation-chart"
import { useAppStore } from "@/lib/store"
import type { UserRole } from "@/lib/sample-data"
import { formatNumber, formatSigned, liveModel, modelName } from "@/lib/model-display"
import { cn } from "@/lib/utils"

const TOP_N = 10

export function WhatIfView({ role }: { role: UserRole }) {
  const router = useRouter()
  const features = useAppStore((s) => s.features)
  const prediction = useAppStore((s) => s.prediction)
  const whatIf = useAppStore((s) => s.whatIf)
  const models = useAppStore((s) => s.models)
  const setSliderDelta = useAppStore((s) => s.setSliderDelta)
  const resetSliders = useAppStore((s) => s.resetSliders)
  const runWhatIfCalculation = useAppStore((s) => s.runWhatIfCalculation)
  const seedPredictionInputs = useAppStore((s) => s.seedPredictionInputs)

  const hasBaseline = prediction.predictedSLR !== null

  // Dynamically select the TOP 10 contributors based on real SHAP contributions
  // (from the exact What-If scenario when simulated, or from the baseline prediction)
  const topFeatures = useMemo(() => {
    if (!hasBaseline) return []

    // 1. If scenario has its own top 10 SHAP contributions, rank by them
    const activeContributions =
      whatIf.top10Contributions && whatIf.top10Contributions.length > 0
        ? whatIf.top10Contributions
        : prediction.shap?.contributions

    if (activeContributions && activeContributions.length > 0) {
      // Sort contributions by absolute SHAP magnitude descending
      const sortedByShap = [...activeContributions]
        .sort((a, b) => Math.abs(b.value) - Math.abs(a.value))

      const featureMap = new Map(features.map((f) => [f.id, f]))
      const result: typeof features = []

      for (const item of sortedByShap) {
        // Find matching feature definition in store
        const feat = featureMap.get(item.id)
        // Only include numeric/independent features that can be modulated with a percentage slider
        if (feat && feat.kind === "independent" && typeof prediction.inputs[feat.id] === "number") {
          result.push(feat)
        }
        if (result.length >= TOP_N) break
      }

      if (result.length >= TOP_N) return result

      // If fewer than TOP_N numeric features matched, fill remaining from independent features
      for (const f of features) {
        if (
          f.kind === "independent" &&
          typeof prediction.inputs[f.id] === "number" &&
          !result.some((r) => r.id === f.id)
        ) {
          result.push(f)
        }
        if (result.length >= TOP_N) break
      }
      return result.slice(0, TOP_N)
    }

    // Fallback if SHAP is not yet loaded: take top numeric independent features
    return features
      .filter((f) => f.kind === "independent" && typeof prediction.inputs[f.id] === "number")
      .slice(0, TOP_N)
  }, [features, hasBaseline, whatIf.top10Contributions, prediction.shap?.contributions, prediction.inputs])

  const chartData = useMemo(
    () =>
      topFeatures.map((f) => {
        const baseline = prediction.inputs[f.id] ?? 0
        const simulated = whatIf.simulatedInputs[f.id] ?? baseline
        return { name: f.name, baseline, simulated, unit: f.unit }
      }),
    [topFeatures, prediction.inputs, whatIf.simulatedInputs],
  )

  const changedCount = topFeatures.filter((f) => (whatIf.sliderDeltaPct[f.id] ?? 0) !== 0).length
  const hasSimulation = whatIf.simulatedSLR !== null
  // Same rounding as runWhatIfCalculation, so "out of date" only fires when the sliders really moved.
  const isStale =
    hasSimulation &&
    topFeatures.some((f) => {
      const base = prediction.inputs[f.id]
      if (typeof base !== "number") return false
      const pct = whatIf.sliderDeltaPct[f.id] ?? 0
      const expected = Number((base * (1 + pct / 100)).toFixed(2))
      const used = whatIf.simulatedInputs[f.id] ?? base
      return pct === 0 ? used !== base && used !== expected : used !== expected
    })

  const live = liveModel(models)
  const liveName = live ? modelName(live) : null
  const baselineFromOtherModel = hasBaseline && liveName !== null && prediction.modelName !== liveName

  const deltaPct =
    whatIf.simulatedSLR !== null && prediction.predictedSLR
      ? ((whatIf.simulatedSLR - prediction.predictedSLR) / prediction.predictedSLR) * 100
      : null
  const deltaMm = whatIf.simulatedSLR !== null && prediction.predictedSLR !== null ? whatIf.simulatedSLR - prediction.predictedSLR : null

  async function handleCalculate() {
    const before = useAppStore.getState().whatIf.simulatedInputs
    await runWhatIfCalculation()
    // runWhatIfCalculation leaves the scenario untouched on failure; say so instead of failing silently.
    if (useAppStore.getState().whatIf.simulatedInputs === before) {
      toast.error("What-if calculation failed", {
        description: "The SLR API did not return a result. Check that the backend is running, then try again.",
      })
    }
  }

  function handleDetailedReport() {
    seedPredictionInputs(whatIf.simulatedInputs)
    router.push(`/${role}/slr-prediction`)
  }

  return (
    <div className="flex flex-1 flex-col">
      <SiteHeader title="What-If Analysis" description="Isolate top contributing features and simulate outcomes" />
      <div className="mx-auto flex w-full max-w-[1600px] flex-1 flex-col gap-5 p-4 md:p-6">
        {!hasBaseline ? (
          <Card>
            <CardContent className="flex flex-col items-center justify-center gap-3 py-16 text-center">
              <div className="rounded-md bg-muted p-2.5">
                <Gauge aria-hidden className="size-5 text-muted-foreground" />
              </div>
              <div className="flex flex-col gap-1">
                <p className="text-sm font-semibold">No baseline prediction yet</p>
                <p className="max-w-sm text-sm text-muted-foreground">
                  Run a prediction on the SLR Prediction page first. That result becomes the baseline for this simulation.
                </p>
              </div>
              <Button className="mt-1" variant="outline" onClick={() => router.push(`/${role}/slr-prediction`)}>
                Go to SLR Prediction
              </Button>
            </CardContent>
          </Card>
        ) : (
          <>
            {/* Outcome readout: baseline, simulation, change */}
            <Card className="py-0" aria-live="polite" aria-busy={whatIf.isSimulating}>
              <dl className="grid grid-cols-1 divide-y divide-border sm:grid-cols-3 sm:divide-x sm:divide-y-0">
                <div className="flex flex-col gap-1 px-5 py-4">
                  <dt className="text-xs font-medium text-muted-foreground">Baseline SLR</dt>
                  <dd className="font-mono text-2xl leading-tight font-semibold text-foreground tabular-nums">
                    {formatNumber(prediction.predictedSLR)}
                    <span className="ml-1 text-sm font-medium text-muted-foreground">mm</span>
                  </dd>
                  <dd className="truncate text-[11px] text-muted-foreground">From the last prediction, {prediction.modelName}</dd>
                </div>
                <div className={cn("flex flex-col gap-1 px-5 py-4 transition-opacity duration-200", whatIf.isSimulating && "opacity-60")}>
                  <dt className="text-xs font-medium text-muted-foreground">Simulated SLR</dt>
                  <dd className="font-mono text-2xl leading-tight font-semibold text-foreground tabular-nums">
                    {hasSimulation ? (
                      <span key={whatIf.simulatedSLR} className="inline-block animate-value-in">
                        {formatNumber(whatIf.simulatedSLR)}
                        <span className="ml-1 text-sm font-medium text-muted-foreground">mm</span>
                      </span>
                    ) : (
                      <span className="text-base font-normal text-muted-foreground">Not calculated</span>
                    )}
                  </dd>
                  <dd className="text-[11px] text-muted-foreground">
                    {whatIf.isSimulating ? "Calculating..." : "Press Quick Calculate after moving sliders"}
                  </dd>
                </div>
                <div className={cn("flex flex-col gap-1 px-5 py-4 transition-opacity duration-200", whatIf.isSimulating && "opacity-60")}>
                  <dt className="text-xs font-medium text-muted-foreground">Change</dt>
                  <dd className="font-mono text-2xl leading-tight font-semibold text-foreground tabular-nums">
                    {deltaMm !== null ? (
                      <span key={deltaMm} className="inline-block animate-value-in">
                        {formatSigned(deltaMm)}
                        <span className="ml-1 text-sm font-medium text-muted-foreground">mm</span>
                      </span>
                    ) : (
                      <span className="text-base font-normal text-muted-foreground">n/a</span>
                    )}
                  </dd>
                  <dd className="font-mono text-[11px] text-muted-foreground tabular-nums">
                    {deltaPct !== null ? `${formatSigned(deltaPct, 1)}% of baseline` : "Relative to the baseline SLR"}
                  </dd>
                </div>
              </dl>
            </Card>

            {(isStale || baselineFromOtherModel) && (
              <div className="flex flex-col gap-2">
                {isStale && (
                  <p role="status" className="flex items-start gap-2 rounded-md border border-accent/50 bg-accent/10 px-3 py-2 text-xs text-foreground">
                    <TriangleAlert aria-hidden className="mt-px size-3.5 shrink-0 text-accent" />
                    Sliders changed since the last calculation. The simulated SLR above is out of date until you press Quick Calculate.
                  </p>
                )}
                {baselineFromOtherModel && (
                  <p className="flex items-start gap-2 rounded-md border border-accent/50 bg-accent/10 px-3 py-2 text-xs text-foreground">
                    <TriangleAlert aria-hidden className="mt-px size-3.5 shrink-0 text-accent" />
                    The baseline came from {prediction.modelName}, but the live model is {liveName}. Re-run the prediction for a
                    like-for-like comparison.
                  </p>
                )}
              </div>
            )}

            <Card>
              <CardHeader className="border-b pb-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex flex-col gap-1">
                    <CardTitle>Isolated parameter controls</CardTitle>
                    <CardDescription>
                      Top {TOP_N} features by contribution. Range is {"±"}15% of the baseline input value.
                    </CardDescription>
                  </div>
                  <Badge variant={changedCount ? "warning" : "secondary"}>
                    {changedCount} of {topFeatures.length} changed
                  </Badge>
                </div>
              </CardHeader>
              <CardContent className="flex flex-col gap-5">
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                  {topFeatures.map((f) => {
                    const baseline = prediction.inputs[f.id] ?? 0
                    const pct = whatIf.sliderDeltaPct[f.id] ?? 0
                    const currentValue = baseline * (1 + pct / 100)
                    const changed = pct !== 0
                    return (
                      <div
                        key={f.id}
                        className={cn(
                          "flex flex-col gap-2 rounded-md border px-3 pt-2.5 pb-2 transition-colors duration-150",
                          changed ? "border-accent/60 bg-accent/5" : "border-border",
                        )}
                      >
                        <div className="flex items-baseline justify-between gap-2">
                          <span className="truncate text-xs font-medium">{f.name}</span>
                          <span
                            className={cn(
                              "shrink-0 font-mono text-xs tabular-nums",
                              changed ? "font-semibold text-foreground" : "text-muted-foreground",
                            )}
                          >
                            {pct > 0 ? "+" : ""}
                            {pct.toFixed(0)}%
                          </span>
                        </div>
                        <Slider
                          min={-15}
                          max={15}
                          step={1}
                          origin={0}
                          value={[pct]}
                          thumbLabel={`${f.name}, change from baseline`}
                          getThumbValueText={(_, v) =>
                            `${v > 0 ? "+" : ""}${v}%, ${(baseline * (1 + v / 100)).toFixed(2)} ${f.unit}`
                          }
                          onValueChange={(val: any) => {
                            const v = Array.isArray(val) ? val[0] : val
                            if (typeof v === "number" && !isNaN(v)) {
                              setSliderDelta(f.id, v)
                            }
                          }}
                        />
                        <div className="flex items-baseline justify-between gap-2 font-mono text-[11px] tabular-nums">
                          <span className="text-muted-foreground">Base {baseline.toFixed(2)}</span>
                          <span className={cn(changed ? "font-medium text-foreground" : "text-muted-foreground")}>
                            {currentValue.toFixed(2)} {f.unit}
                          </span>
                        </div>
                      </div>
                    )
                  })}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Button onClick={handleCalculate} disabled={whatIf.isSimulating} className="min-w-36">
                    {whatIf.isSimulating ? <Loader2 className="size-4 animate-spin" /> : <Calculator className="size-4" />}
                    {whatIf.isSimulating ? "Calculating..." : "Quick Calculate"}
                  </Button>
                  <Button variant="outline" onClick={resetSliders} disabled={whatIf.isSimulating}>
                    <RotateCcw className="size-4" />
                    Reset Sliders
                  </Button>
                  {whatIf.simulatedSLR !== null && (
                    <Button variant="secondary" onClick={handleDetailedReport} disabled={whatIf.isSimulating}>
                      <FileSearch className="size-4" />
                      Detailed Report
                    </Button>
                  )}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Baseline vs simulation</CardTitle>
                <CardDescription>Compare the simulated SLR and feature values against the baseline.</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid gap-6 lg:grid-cols-2">
                  <div className="overflow-x-auto rounded-md border">
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Feature</TableHead>
                          <TableHead className="text-right">Baseline</TableHead>
                          <TableHead className="text-right">Simulated</TableHead>
                          <TableHead className="text-right">{"Δ"}%</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {topFeatures.map((f) => {
                          const baseline = prediction.inputs[f.id] ?? 0
                          const pct = whatIf.sliderDeltaPct[f.id] ?? 0
                          const simulated = baseline * (1 + pct / 100)
                          const changed = pct !== 0
                          return (
                            <TableRow key={f.id} className={cn(!changed && "text-muted-foreground")}>
                              <TableCell className={cn("relative text-xs", changed && "font-medium text-foreground")}>
                                {changed && <span aria-hidden className="absolute inset-y-1.5 left-0 w-[3px] rounded-r-sm bg-accent" />}
                                {f.name}
                                {changed && <span className="sr-only"> (changed)</span>}
                              </TableCell>
                              <TableCell className="text-right font-mono text-xs tabular-nums">{baseline.toFixed(2)}</TableCell>
                              <TableCell className={cn("text-right font-mono text-xs tabular-nums", changed && "font-medium text-foreground")}>
                                {simulated.toFixed(2)}
                              </TableCell>
                              <TableCell className="text-right font-mono text-xs tabular-nums">
                                {pct > 0 ? "+" : ""}
                                {pct.toFixed(0)}%
                              </TableCell>
                            </TableRow>
                          )
                        })}
                        <TableRow className="bg-sunken font-semibold hover:bg-sunken">
                          <TableCell className="text-xs">Predicted SLR (mm)</TableCell>
                          <TableCell className="text-right font-mono text-xs tabular-nums">{prediction.predictedSLR?.toFixed(2)}</TableCell>
                          <TableCell className="text-right font-mono text-xs tabular-nums">
                            {whatIf.simulatedSLR !== null ? whatIf.simulatedSLR.toFixed(2) : "n/a"}
                          </TableCell>
                          <TableCell className="text-right font-mono text-xs tabular-nums">
                            {whatIf.simulatedSLR !== null && prediction.predictedSLR
                              ? `${formatSigned(((whatIf.simulatedSLR - prediction.predictedSLR) / prediction.predictedSLR) * 100, 1)}%`
                              : "n/a"}
                          </TableCell>
                        </TableRow>
                      </TableBody>
                    </Table>
                  </div>
                  <div className="flex flex-col gap-2">
                    <p className="text-xs font-medium text-muted-foreground">Parameter change from baseline (last calculation)</p>
                    <BaselineVsSimulationChart data={chartData} />
                  </div>
                </div>
              </CardContent>
            </Card>
          </>
        )}
      </div>
    </div>
  )
}
