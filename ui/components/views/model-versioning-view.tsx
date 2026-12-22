"use client"

import { useState } from "react"
import { CircleCheck, FileStack, Info, Trash2 } from "lucide-react"
import { SiteHeader } from "@/components/site-header"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Badge } from "@/components/ui/badge"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { ModelDetailsSheet } from "@/components/model-details-sheet"
import { UploadModelDialog } from "@/components/upload-model-dialog"
import { ModelCompareBenchmark } from "@/components/model-compare-benchmark"
import { ModelStatusBadge } from "@/components/model-status-badge"
import { ProjectModelHistory } from "@/components/project-model-history"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useProjectModels } from "@/lib/project-catalog"
import { useAppStore } from "@/lib/store"
import type { ModelRecord, UserRole } from "@/lib/sample-data"
import {
  fileBaseName,
  formatDate,
  formatNumber,
  liveModel,
  metricsBasisLabel,
  modelName,
  servingState,
} from "@/lib/model-display"
import { cn } from "@/lib/utils"
import { toast } from "sonner"

const MAX_COMPARE = 4

function Metric({ label, value, unit, emphasis }: { label: string; value: string; unit?: string; emphasis?: boolean }) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <dt className="text-[11px] text-muted-foreground">{label}</dt>
      <dd className={cn("font-mono font-semibold text-foreground tabular-nums", emphasis ? "text-3xl leading-none tracking-[-0.02em]" : "text-lg leading-tight")}>
        {value}
        {unit && <span className="ml-1 text-xs font-medium text-muted-foreground">{unit}</span>}
      </dd>
    </div>
  )
}

export function ModelVersioningView({ role }: { role: UserRole }) {
  const auth = useAppStore((s) => s.auth)
  const storeModels = useAppStore((s) => s.models)
  const datasets = useAppStore((s) => s.datasets)
  const removeModel = useAppStore((s) => s.removeModel)
  const selectModel = useAppStore((s) => s.selectModel)

  const { models: projectModels, error: projectError } = useProjectModels()
  const [selected, setSelected] = useState<string[]>([])
  const [compareOpen, setCompareOpen] = useState(false)
  const [pending, setPending] = useState<{ id: string; previousId?: string } | null>(null)
  const pendingId = pending?.id ?? null
  // selectModel updates the store optimistically before the API answers. Until it does, keep showing the
  // previous live model so a model the API may reject is never displayed as live.
  const models = pending
    ? storeModels.map((m) => ({ ...m, isSelected: m.id === pending.previousId }))
    : storeModels

  function toggleSelect(id: string) {
    setSelected((prev) => {
      if (prev.includes(id)) return prev.filter((s) => s !== id)
      if (prev.length >= MAX_COMPARE) {
        toast.error(`You can compare up to ${MAX_COMPARE} models at once.`)
        return prev
      }
      return [...prev, id]
    })
  }

  async function handleSelectModel(m: ModelRecord) {
    if (!auth) return
    setPending({ id: m.id, previousId: storeModels.find((x) => x.isSelected)?.id })
    await selectModel(m.id, auth)
    setPending(null)
    // Report what the API decided; selectModel reverts the selection when the backend rejects it.
    const nowSelected = useAppStore.getState().models.find((x) => x.id === m.id)?.isSelected
    if (nowSelected) {
      toast.success(`${modelName(m)} is now the live model`, {
        description: "SLR Prediction and What-If Analysis now use this model.",
      })
    } else {
      toast.error(`${modelName(m)} was not selected`, {
        description: "The API cannot serve this model, so the live model is unchanged.",
      })
    }
  }

  const datasetName = (id: string) => datasets.find((d) => d.id === id)?.fileName ?? "Not recorded"
  const selectedModels = models.filter((m) => selected.includes(m.id))
  const live = liveModel(models)

  return (
    <div className="flex flex-1 flex-col">
      <SiteHeader title="Model Versioning" description="Production models and their version history" showServingStatus={false} />
      <Tabs defaultValue="slr" className="mx-auto flex w-full max-w-[1600px] flex-1 flex-col gap-5 p-4 md:p-6">
        <TabsList aria-label="Prediction task">
          <TabsTrigger value="slr" className="px-4">SLR</TabsTrigger>
          <TabsTrigger value="deflection" className="px-4">Deflection</TabsTrigger>
          <TabsTrigger value="endurance" className="px-4">Endurance</TabsTrigger>
        </TabsList>

        {(["deflection", "endurance"] as const).map((pane) => (
          <TabsContent key={pane} value={pane} className="flex flex-col gap-5">
            {projectError && (
              <p role="alert" className="text-sm text-destructive">
                {projectError}
              </p>
            )}
            {!projectModels && !projectError && <p className="text-sm text-muted-foreground">Loading model history</p>}
            {projectModels?.filter((m) => m.pane === pane).map((m) => <ProjectModelHistory key={m.key} model={m} />)}
            <p className="text-xs text-muted-foreground">
              One version of each model is kept servable, so there is nothing to switch here. Errors are only comparable between
              versions tested on the same data.
            </p>
          </TabsContent>
        ))}

        <TabsContent value="slr" className="flex flex-col gap-5">
        {/* Live model */}
        {live ? (
          <Card key={live.id} className="animate-value-in">
            <CardHeader className="border-b pb-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex min-w-0 flex-col gap-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <ModelStatusBadge state="live" />
                    <CardTitle className="text-lg">{modelName(live)}</CardTitle>
                  </div>
                  <CardDescription className="font-mono text-xs">
                    {live.id}
                    <span className="mx-1.5 text-border">/</span>
                    {fileBaseName(live.fileName)}
                  </CardDescription>
                </div>
                <ModelDetailsSheet
                  model={live}
                  trigger={
                    <Button size="sm" variant="outline">
                      <Info className="size-3.5" />
                      Details
                    </Button>
                  }
                />
              </div>
            </CardHeader>
            <CardContent className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
              <dl className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-4 lg:grid-cols-2 xl:grid-cols-4">
                <div className="col-span-2 sm:col-span-4 lg:col-span-2 xl:col-span-4">
                  <Metric label="Holdout MAPE" value={formatNumber(live.metrics.mape)} unit="%" emphasis />
                </div>
                <Metric label="MAE" value={formatNumber(live.metrics.mae)} unit="mm" />
                <Metric label="RMSE" value={formatNumber(live.metrics.rmse)} unit="mm" />
                <Metric label="R²" value={formatNumber(live.metrics.r2, 4)} />
                {live.cvMetrics ? (
                  <Metric
                    label="CV MAPE"
                    value={`${formatNumber(live.cvMetrics.mape_mean)} ± ${formatNumber(live.cvMetrics.mape_std)}`}
                    unit="%"
                  />
                ) : (
                  <Metric label="CV MAPE" value="n/a" />
                )}
              </dl>
              <dl className="grid grid-cols-1 gap-x-6 gap-y-2.5 text-xs sm:grid-cols-2">
                {[
                  { label: "Algorithm", value: live.algorithm },
                  { label: "Training data", value: datasetName(live.datasetId), mono: true },
                  { label: "Conditions", value: live.conditionSet ?? "n/a" },
                  { label: "Features", value: `${live.featureIds.length} model inputs` },
                  {
                    label: "Evaluation",
                    value: `${metricsBasisLabel(live)}${live.holdout ? `, ${live.holdout.rows} rows / ${live.holdout.groups} tyre groups` : ""}`,
                  },
                  {
                    label: live.promotedAt ? "Promoted" : "Registered",
                    value: formatDate(live.promotedAt ?? live.uploadedAt),
                  },
                  ...(live.trainedRows ? [{ label: "Trained rows", value: live.trainedRows.toLocaleString("en-US"), mono: true }] : []),
                  ...(live.targetTransform ? [{ label: "Target", value: live.targetTransform, mono: true }] : []),
                ].map((row) => (
                  <div key={row.label} className="flex min-w-0 flex-col gap-0.5 border-b border-dashed border-border pb-2">
                    <dt className="text-muted-foreground">{row.label}</dt>
                    <dd className={cn("break-words text-foreground", row.mono && "font-mono")}>{row.value}</dd>
                  </div>
                ))}
              </dl>
            </CardContent>
          </Card>
        ) : (
          <Card>
            <CardContent className="py-8 text-center text-sm text-muted-foreground">
              No live model reported. The registry is read from the SLR API when it is reachable.
            </CardContent>
          </Card>
        )}

        {/* Registry */}
        <Card className="gap-0 py-0">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-3">
            <div className="flex flex-col gap-0.5">
              <h2 className="text-[15px] font-semibold tracking-[-0.005em]">Model registry</h2>
              <p className="text-xs text-muted-foreground">
                {models.length} model{models.length === 1 ? "" : "s"} available. Select up to {MAX_COMPARE} to benchmark.
                Metrics from different evaluation sets are not directly comparable.
              </p>
            </div>
            <div className="flex items-center gap-2">
              {selected.length >= 2 && (
                <Button size="sm" variant="secondary" onClick={() => setCompareOpen(true)}>
                  <FileStack className="size-4" />
                  Compare Selected ({selected.length})
                </Button>
              )}
              <UploadModelDialog />
            </div>
          </div>

          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead className="w-10 pl-4">
                  <span className="sr-only">Compare</span>
                </TableHead>
                <TableHead>Model</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">MAPE</TableHead>
                <TableHead className="text-right">MAE</TableHead>
                <TableHead className="text-right">RMSE</TableHead>
                <TableHead className="text-right">R²</TableHead>
                <TableHead>Evaluated on</TableHead>
                <TableHead>Training data</TableHead>
                <TableHead className="pr-4 text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {models.map((m) => {
                const state = servingState(m)
                return (
                  <TableRow
                    key={m.id}
                    data-state={selected.includes(m.id) ? "selected" : undefined}
                    className={cn(m.isSelected && "bg-primary/[0.04]")}
                  >
                    <TableCell className="pl-4">
                      <Checkbox
                        checked={selected.includes(m.id)}
                        onCheckedChange={() => toggleSelect(m.id)}
                        aria-label={`Select ${modelName(m)} for comparison`}
                      />
                    </TableCell>
                    <TableCell className="max-w-[280px]">
                      <div className="flex min-w-0 flex-col gap-0.5">
                        <span className="truncate text-sm font-medium text-foreground" title={modelName(m)}>
                          {modelName(m)}
                        </span>
                        <span className="truncate font-mono text-[11px] text-muted-foreground" title={m.fileName}>
                          {m.algorithm}
                        </span>
                      </div>
                    </TableCell>
                    <TableCell>
                      <ModelStatusBadge state={state} />
                    </TableCell>
                    <TableCell className={cn("text-right font-mono text-xs tabular-nums", m.isSelected && "font-semibold")}>
                      {formatNumber(m.metrics.mape)}%
                    </TableCell>
                    <TableCell className="text-right font-mono text-xs tabular-nums">{formatNumber(m.metrics.mae)}</TableCell>
                    <TableCell className="text-right font-mono text-xs tabular-nums">{formatNumber(m.metrics.rmse)}</TableCell>
                    <TableCell className="text-right font-mono text-xs tabular-nums">{formatNumber(m.metrics.r2, 3)}</TableCell>
                    <TableCell className="min-w-28 text-xs whitespace-normal text-muted-foreground">{metricsBasisLabel(m)}</TableCell>
                    <TableCell className="font-mono text-xs text-muted-foreground">{datasetName(m.datasetId)}</TableCell>
                    <TableCell className="pr-4">
                      <div className="flex items-center justify-end gap-1.5">
                        <ModelDetailsSheet
                          model={m}
                          trigger={
                            <Button size="sm" variant="ghost" aria-label={`Details for ${modelName(m)}`}>
                              <Info className="size-3.5" />
                              <span className="hidden xl:inline">Details</span>
                            </Button>
                          }
                        />
                        <Button
                          size="sm"
                          variant={m.isSelected ? "secondary" : "outline"}
                          className="min-w-[4.75rem]"
                          disabled={m.isSelected || pendingId !== null}
                          onClick={() => handleSelectModel(m)}
                        >
                          {m.isSelected ? (
                            <>
                              <CircleCheck className="size-3.5" />
                              Selected
                            </>
                          ) : pendingId === m.id ? (
                            "Selecting..."
                          ) : (
                            "Select"
                          )}
                        </Button>
                        <AlertDialog>
                          <AlertDialogTrigger asChild>
                            <Button
                              size="icon"
                              variant="ghost"
                              className="size-7 shrink-0 text-destructive hover:bg-destructive/10 hover:text-destructive"
                              aria-label={`Remove ${modelName(m)}`}
                            >
                              <Trash2 className="size-3.5" />
                            </Button>
                          </AlertDialogTrigger>
                          <AlertDialogContent>
                            <AlertDialogHeader>
                              <AlertDialogTitle>Remove {modelName(m)}?</AlertDialogTitle>
                              <AlertDialogDescription>
                                This removes the model from the list in this browser session. The backend registry and
                                model files are not changed.
                              </AlertDialogDescription>
                            </AlertDialogHeader>
                            <AlertDialogFooter>
                              <AlertDialogCancel>Cancel</AlertDialogCancel>
                              <AlertDialogAction variant="destructive" onClick={() => auth && removeModel(m.id, auth)}>
                                Remove
                              </AlertDialogAction>
                            </AlertDialogFooter>
                          </AlertDialogContent>
                        </AlertDialog>
                      </div>
                    </TableCell>
                  </TableRow>
                )
              })}
              {models.length === 0 && (
                <TableRow className="hover:bg-transparent">
                  <TableCell colSpan={10} className="py-10 text-center text-sm text-muted-foreground">
                    No models loaded. The registry is read from the SLR API when it is reachable.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </Card>

        {models.some((m) => servingState(m) === "not-servable") && (
          <p className="flex items-start gap-2 text-xs text-muted-foreground">
            <Badge variant="secondary" className="shrink-0">Reference only</Badge>
            Registry entries kept for benchmarking. The API has no servable artifact for them and rejects selection.
          </p>
        )}
        </TabsContent>
      </Tabs>

      <ModelCompareBenchmark models={selectedModels} open={compareOpen} onOpenChange={setCompareOpen} />
    </div>
  )
}
