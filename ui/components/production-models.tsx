"use client"

import { CircleCheck, TriangleAlert } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Card } from "@/components/ui/card"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatError } from "@/components/project-model-history"
import { formatNumber, modelName } from "@/lib/model-display"
import type { ProjectModel } from "@/lib/project-catalog"
import type { ModelRecord } from "@/lib/sample-data"

const SLR_CAVEAT = "Misses the 1.5% MAPE goal; some tyre sizes were tested with different reference loads."

interface Row {
  key: string
  task: string
  model: string
  mae: string
  r2: string
  mape: string
  ok: boolean | null
  state: string
  served: number | null
  caveat: string
}

/** Every model users can run, with its hold-out result on unseen tyre sizes and its current state. */
export function ProductionModels({
  slr,
  telemetry,
  projectModels,
  error,
}: {
  slr: ModelRecord | undefined
  telemetry: { modelLoaded: boolean; totalPredictionsServed: number } | null
  projectModels: ProjectModel[] | null
  error: string | null
}) {
  const rows: Row[] = []
  if (slr) {
    rows.push({
      key: "slr",
      task: "SLR",
      model: modelName(slr),
      mae: `${formatError(slr.metrics.mae)} mm`,
      r2: formatNumber(slr.metrics.r2, 3),
      mape: `${formatNumber(slr.metrics.mape, 1)}%`,
      ok: telemetry?.modelLoaded ?? null,
      state: telemetry?.modelLoaded ? "Loaded" : "Not loaded",
      served: telemetry?.totalPredictionsServed ?? null,
      caveat: SLR_CAVEAT,
    })
  }
  for (const m of projectModels ?? []) {
    const live = m.versions.find((v) => v.status === "live")
    if (!live) continue
    rows.push({
      key: m.key,
      task: m.title,
      model: live.model,
      mae: `${formatError(live.holdout.mae)} ${m.unit}`,
      r2: formatNumber(live.holdout.r2, 3),
      mape: live.holdout.mape === null ? "n/a" : `${formatNumber(live.holdout.mape, 1)}%`,
      ok: m.artifact === "verified",
      state: m.artifact !== "verified" ? "File problem" : m.loaded ? "Loaded" : "Ready, loads on first use",
      served: m.predictionsServed,
      caveat: m.caveat,
    })
  }

  return (
    <Card className="gap-0 py-0">
      <div className="flex flex-col gap-0.5 border-b px-5 py-3">
        <h2 className="text-[15px] font-semibold tracking-[-0.005em]">Production models</h2>
        <p className="text-xs text-muted-foreground">Accuracy on tyre sizes held out of training</p>
      </div>
      {error && (
        <p role="alert" className="border-b px-5 py-2 text-xs text-destructive">
          {error}
        </p>
      )}
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead className="pl-5">Prediction and known limit</TableHead>
            <TableHead className="text-right">MAE</TableHead>
            <TableHead className="text-right">R²</TableHead>
            <TableHead className="text-right">MAPE</TableHead>
            <TableHead>State</TableHead>
            <TableHead className="pr-5 text-right">Served</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((r) => (
            <TableRow key={r.key}>
              <TableCell className="min-w-56 pl-5 align-top whitespace-normal">
                <div className="flex flex-col gap-0.5">
                  <span className="text-sm font-medium">{r.task}</span>
                  <span className="text-[11px] text-muted-foreground">{r.model}</span>
                  <span className="mt-1 max-w-md text-xs text-muted-foreground">{r.caveat}</span>
                </div>
              </TableCell>
              <TableCell className="text-right align-top font-mono text-xs tabular-nums">{r.mae}</TableCell>
              <TableCell className="text-right align-top font-mono text-xs tabular-nums">{r.r2}</TableCell>
              <TableCell className="text-right align-top font-mono text-xs tabular-nums">{r.mape}</TableCell>
              <TableCell className="align-top">
                <Badge variant={r.ok === false ? "destructive" : "secondary"}>
                  {r.ok === false ? <TriangleAlert aria-hidden /> : <CircleCheck aria-hidden />}
                  {r.state === "Ready, loads on first use" ? "Ready" : r.state}
                </Badge>
              </TableCell>
              <TableCell className="pr-5 text-right align-top font-mono text-xs tabular-nums">{r.served ?? "n/a"}</TableCell>
            </TableRow>
          ))}
          {rows.length === 0 && (
            <TableRow className="hover:bg-transparent">
              <TableCell colSpan={6} className="py-8 text-center text-xs text-muted-foreground">
                Model information is read from the API when it is reachable.
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>
    </Card>
  )
}
