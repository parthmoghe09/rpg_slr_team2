"use client"

import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Badge } from "@/components/ui/badge"
import { ModelErrorMetricsChart, ModelR2Gauge } from "@/components/model-metrics-chart"
import { ModelStatusBadge } from "@/components/model-status-badge"
import type { ModelRecord } from "@/lib/sample-data"
import { useAppStore } from "@/lib/store"
import { fileBaseName, formatDate, formatNumber, metricsBasisLabel, modelName, servingState } from "@/lib/model-display"

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-2.5">
      <h3 className="text-xs font-semibold text-foreground">{title}</h3>
      {children}
    </section>
  )
}

export function ModelDetailsSheet({ model, trigger }: { model: ModelRecord; trigger: React.ReactNode }) {
  const datasets = useAppStore((s) => s.datasets)
  const dataset = datasets.find((d) => d.id === model.datasetId)
  const hyper = Object.entries(model.hyperparameters)

  return (
    <Sheet>
      <SheetTrigger render={trigger as React.ReactElement} />
      <SheetContent side="top" className="h-[85vh] gap-0 overflow-y-auto sm:max-w-none">
        <SheetHeader className="border-b px-5 py-4">
          <div className="flex flex-wrap items-center gap-2 pr-10">
            <ModelStatusBadge state={servingState(model)} />
            <SheetTitle className="text-lg font-semibold">{modelName(model)}</SheetTitle>
          </div>
          <SheetDescription className="font-mono text-xs">
            {model.id}
            <span className="mx-1.5 text-border">/</span>
            {fileBaseName(model.fileName)}
          </SheetDescription>
        </SheetHeader>
        <div className="mx-auto grid w-full max-w-[1600px] gap-8 px-5 py-5 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
          <div className="flex min-w-0 flex-col gap-7">
            <Section title="Evaluation">
              <div className="grid gap-5 sm:grid-cols-[minmax(0,1fr)_auto]">
                <div className="flex flex-col gap-4">
                  <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    {[
                      { label: "MAPE", value: `${formatNumber(model.metrics.mape)}%` },
                      { label: "MAE", value: `${formatNumber(model.metrics.mae)} mm` },
                      { label: "RMSE", value: `${formatNumber(model.metrics.rmse)} mm` },
                      { label: "R²", value: formatNumber(model.metrics.r2, 4) },
                    ].map((m) => (
                      <div key={m.label} className="flex flex-col gap-0.5 rounded-md border bg-sunken px-3 py-2">
                        <dt className="text-[11px] text-muted-foreground">{m.label}</dt>
                        <dd className="font-mono text-base font-semibold tabular-nums">{m.value}</dd>
                      </div>
                    ))}
                  </dl>
                  <p className="text-xs text-muted-foreground">
                    {model.metricsBasis ?? metricsBasisLabel(model)}
                    {model.holdout ? ` (${model.holdout.rows} rows, ${model.holdout.groups} tyre groups).` : "."}
                    {model.cvMetrics &&
                      ` Cross-validation MAPE ${formatNumber(model.cvMetrics.mape_mean)} ± ${formatNumber(model.cvMetrics.mape_std)}% (${model.cvMetrics.basis}).`}
                  </p>
                  <ModelErrorMetricsChart metrics={model.metrics} />
                </div>
                <div className="flex flex-col items-center justify-center gap-1">
                  <ModelR2Gauge r2={model.metrics.r2} />
                  <span className="text-[11px] text-muted-foreground">R² score</span>
                </div>
              </div>
            </Section>

            <Section title="Provenance">
              <dl className="grid grid-cols-1 gap-x-6 gap-y-2 text-xs sm:grid-cols-2">
                {[
                  { label: "Algorithm", value: model.algorithm },
                  { label: "Training data", value: dataset ? `${dataset.fileName} (${dataset.modelFileName})` : model.datasetId },
                  { label: "Conditions", value: model.conditionSet ?? "n/a" },
                  { label: "Registry status", value: model.status ?? "Browser-local upload" },
                  { label: "Registered", value: formatDate(model.uploadedAt) },
                  ...(model.promotedAt ? [{ label: "Promoted", value: formatDate(model.promotedAt) }] : []),
                  ...(model.trainedRows ? [{ label: "Trained rows", value: model.trainedRows.toLocaleString("en-US") }] : []),
                  ...(model.targetTransform ? [{ label: "Target transform", value: model.targetTransform }] : []),
                  { label: "Artifact", value: model.fileName },
                ].map((row) => (
                  <div key={row.label} className="flex min-w-0 flex-col gap-0.5 border-b border-dashed border-border pb-2">
                    <dt className="text-muted-foreground">{row.label}</dt>
                    <dd className="font-mono break-words text-foreground">{row.value}</dd>
                  </div>
                ))}
              </dl>
            </Section>
          </div>

          <div className="flex min-w-0 flex-col gap-7">
            <Section title="Hyperparameters">
              {hyper.length === 0 ? (
                <p className="text-xs text-muted-foreground">No hyperparameters recorded in the registry.</p>
              ) : (
                <div className="overflow-x-auto rounded-md border">
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Parameter</TableHead>
                        <TableHead className="text-right">Value</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {hyper.map(([k, v]) => (
                        <TableRow key={k}>
                          <TableCell className="font-mono text-xs">{k}</TableCell>
                          <TableCell className="text-right font-mono text-xs tabular-nums">{v}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              )}
            </Section>

            <Section title={`Feature list used (${model.featureIds.length})`}>
              <div className="flex flex-wrap gap-1.5">
                {model.featureIds.map((f) => (
                  <Badge key={f} variant="secondary" className="font-mono">
                    {f}
                  </Badge>
                ))}
              </div>
            </Section>
          </div>
        </div>
      </SheetContent>
    </Sheet>
  )
}
