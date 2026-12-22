"use client"

import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Bar, BarChart, CartesianGrid, Cell, LabelList, XAxis, YAxis } from "recharts"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { ModelStatusBadge } from "@/components/model-status-badge"
import { useReducedMotion } from "@/hooks/use-reduced-motion"
import type { ModelRecord } from "@/lib/sample-data"
import { useAppStore } from "@/lib/store"
import { formatNumber, metricsBasisLabel, modelName, servingState } from "@/lib/model-display"
import { cn } from "@/lib/utils"

const mapeConfig: ChartConfig = { mape: { label: "MAPE (%)", color: "var(--chart-1)" } }

type Row = { label: string; get: (m: ModelRecord) => number; digits: number; lowerIsBetter: boolean; unit?: string }

const METRIC_ROWS: Row[] = [
  { label: "MAPE", get: (m) => m.metrics.mape, digits: 2, lowerIsBetter: true, unit: "%" },
  { label: "MAE", get: (m) => m.metrics.mae, digits: 2, lowerIsBetter: true, unit: "mm" },
  { label: "RMSE", get: (m) => m.metrics.rmse, digits: 2, lowerIsBetter: true, unit: "mm" },
  { label: "R²", get: (m) => m.metrics.r2, digits: 4, lowerIsBetter: false },
]

export function ModelCompareBenchmark({
  models,
  open,
  onOpenChange,
}: {
  models: ModelRecord[]
  open: boolean
  onOpenChange: (v: boolean) => void
}) {
  const reduceMotion = useReducedMotion()
  const datasets = useAppStore((s) => s.datasets)
  const allHyperparamKeys = Array.from(new Set(models.flatMap((m) => Object.keys(m.hyperparameters))))
  const bases = new Set(models.map((m) => metricsBasisLabel(m)))
  const chartData = models.map((m) => ({ id: m.id, name: modelName(m), mape: m.metrics.mape, live: m.isSelected }))
  const gridCols = { gridTemplateColumns: `160px repeat(${models.length}, minmax(180px, 1fr))` }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="flex h-[90vh] w-[95vw] max-w-none flex-col sm:max-w-none">
        <DialogHeader>
          <DialogTitle>Model Benchmarking Suite</DialogTitle>
          <DialogDescription>Parallel comparison of {models.length} candidate models.</DialogDescription>
        </DialogHeader>
        <div className="flex min-h-0 flex-col gap-6 overflow-auto pr-1">
          {bases.size > 1 && (
            <p className="rounded-md border border-accent/50 bg-accent/10 px-3 py-2 text-xs text-foreground">
              These models were evaluated on different test sets ({Array.from(bases).join("; ")}). Compare their metrics with
              care.
            </p>
          )}

          <div className="overflow-x-auto">
            <div className="grid min-w-fit gap-3" style={gridCols}>
              <div />
              {models.map((m) => (
                <div key={m.id} className="flex min-w-0 flex-col gap-1.5 rounded-md border bg-sunken p-2.5">
                  <ModelStatusBadge state={servingState(m)} />
                  <p className="truncate text-xs font-semibold" title={modelName(m)}>
                    {modelName(m)}
                  </p>
                  <p className="truncate font-mono text-[11px] text-muted-foreground" title={m.algorithm}>
                    {m.algorithm}
                  </p>
                </div>
              ))}
            </div>
          </div>

          <section className="flex flex-col gap-2">
            <h3 className="text-xs font-semibold">Validation metrics</h3>
            <div className="overflow-x-auto rounded-md border">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="w-40">Metric</TableHead>
                    {models.map((m) => (
                      <TableHead key={m.id} className="text-right">
                        {modelName(m)}
                      </TableHead>
                    ))}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {METRIC_ROWS.map((row) => {
                    const values = models.map(row.get)
                    const best = row.lowerIsBetter ? Math.min(...values) : Math.max(...values)
                    return (
                      <TableRow key={row.label}>
                        <TableCell className="text-xs text-muted-foreground">
                          {row.label}
                          {row.unit && <span className="ml-1 font-mono text-[11px]">({row.unit})</span>}
                        </TableCell>
                        {models.map((m, i) => (
                          <TableCell
                            key={m.id}
                            className={cn("text-right font-mono text-xs tabular-nums", values[i] === best && models.length > 1 && "font-semibold text-foreground")}
                          >
                            {formatNumber(values[i], row.digits)}
                            {values[i] === best && models.length > 1 && <span className="sr-only"> (best)</span>}
                          </TableCell>
                        ))}
                      </TableRow>
                    )
                  })}
                  <TableRow>
                    <TableCell className="text-xs text-muted-foreground">Evaluated on</TableCell>
                    {models.map((m) => (
                      <TableCell key={m.id} className="text-right text-xs">
                        {metricsBasisLabel(m)}
                      </TableCell>
                    ))}
                  </TableRow>
                  <TableRow>
                    <TableCell className="text-xs text-muted-foreground">Training data</TableCell>
                    {models.map((m) => (
                      <TableCell key={m.id} className="text-right font-mono text-xs">
                        {datasets.find((d) => d.id === m.datasetId)?.fileName ?? m.datasetId ?? "n/a"}
                      </TableCell>
                    ))}
                  </TableRow>
                </TableBody>
              </Table>
            </div>
          </section>

          <section className="flex flex-col gap-2">
            <h3 className="text-xs font-semibold">MAPE by model (lower is better)</h3>
            <ChartContainer
              config={mapeConfig}
              className="aspect-auto w-full"
              style={{ height: Math.max(120, models.length * 34 + 24) }}
              role="img"
              aria-label={`MAPE: ${chartData.map((d) => `${d.name} ${d.mape.toFixed(2)}%`).join(", ")}`}
            >
              <BarChart data={chartData} layout="vertical" margin={{ left: 4, right: 56, top: 4, bottom: 4 }} barCategoryGap={8}>
                <CartesianGrid horizontal={false} strokeDasharray="2 4" />
                <XAxis type="number" tickLine={false} axisLine={false} tick={{ fontSize: 11 }} unit="%" />
                <YAxis type="category" dataKey="name" tickLine={false} axisLine={false} width={200} tick={{ fontSize: 11 }} />
                <ChartTooltip cursor={{ fill: "var(--muted)", opacity: 0.5 }} content={<ChartTooltipContent hideIndicator />} />
                <Bar dataKey="mape" radius={2} isAnimationActive={!reduceMotion} animationDuration={240}>
                  {chartData.map((d) => (
                    <Cell key={d.id} fill={d.live ? "var(--data-up)" : "var(--chart-1)"} />
                  ))}
                  <LabelList
                    dataKey="mape"
                    position="right"
                    formatter={(v) => (typeof v === "number" ? `${v.toFixed(2)}%` : String(v ?? ""))}
                    className="fill-foreground font-mono text-[11px]"
                  />
                </Bar>
              </BarChart>
            </ChartContainer>
            {chartData.some((d) => d.live) && (
              <p className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
                <span aria-hidden className="size-2 rounded-[2px] bg-data-up" />
                Live model
              </p>
            )}
          </section>

          <section className="flex flex-col gap-2">
            <h3 className="text-xs font-semibold">Hyperparameter matrix</h3>
            <div className="overflow-x-auto rounded-md border">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="w-40">Parameter</TableHead>
                    {models.map((m) => (
                      <TableHead key={m.id} className="text-right">
                        {modelName(m)}
                      </TableHead>
                    ))}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {allHyperparamKeys.map((key) => (
                    <TableRow key={key}>
                      <TableCell className="font-mono text-xs text-muted-foreground">{key}</TableCell>
                      {models.map((m) => (
                        <TableCell key={m.id} className="text-right font-mono text-xs tabular-nums">
                          {m.hyperparameters[key] ?? "n/a"}
                        </TableCell>
                      ))}
                    </TableRow>
                  ))}
                  {allHyperparamKeys.length === 0 && (
                    <TableRow>
                      <TableCell colSpan={models.length + 1} className="text-center text-xs text-muted-foreground">
                        No hyperparameters recorded.
                      </TableCell>
                    </TableRow>
                  )}
                </TableBody>
              </Table>
            </div>
          </section>
        </div>
      </DialogContent>
    </Dialog>
  )
}
