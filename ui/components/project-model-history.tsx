"use client"

import { Archive, Ban, CircleCheck, TriangleAlert } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatDate, formatNumber } from "@/lib/model-display"
import type { HoldoutMetrics, ModelVersion, ProjectModel } from "@/lib/project-catalog"
import { cn } from "@/lib/utils"

/** Decimals suited to the size of an error value (mm and h need two, kg none). */
export function formatError(v: number | null | undefined) {
  return formatNumber(v, v !== null && v !== undefined && v >= 100 ? 0 : 2)
}

function VersionBadge({ status }: { status: ModelVersion["status"] }) {
  const { label, variant, Icon } = {
    live: { label: "Live", variant: "live" as const, Icon: CircleCheck },
    superseded: { label: "Superseded", variant: "secondary" as const, Icon: Archive },
    "not-released": { label: "Not released", variant: "outline" as const, Icon: Ban },
  }[status]
  return (
    <Badge variant={variant}>
      <Icon aria-hidden />
      {label}
    </Badge>
  )
}

function MetricCells({ h, strong }: { h: HoldoutMetrics; strong?: boolean }) {
  return (
    <>
      <TableCell className={cn("text-right align-top font-mono text-xs tabular-nums", strong && "font-semibold")}>{formatError(h.mae)}</TableCell>
      <TableCell className="text-right align-top font-mono text-xs tabular-nums">{formatError(h.rmse)}</TableCell>
      <TableCell className="text-right align-top font-mono text-xs tabular-nums">{formatNumber(h.r2, 3)}</TableCell>
      <TableCell className="text-right align-top font-mono text-xs tabular-nums">{h.mape === null ? "n/a" : `${formatNumber(h.mape, 1)}%`}</TableCell>
    </>
  )
}

export function ProjectModelHistory({ model }: { model: ProjectModel }) {
  const live = model.versions.find((v) => v.status === "live")
  return (
    <Card className="gap-0 py-0">
      <CardHeader className="border-b py-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="flex min-w-0 flex-col gap-1">
            <CardTitle>{model.title}</CardTitle>
            <CardDescription>
              {live ? `${live.version}: ${live.model}. ` : ""}Trained on {model.trainedOn}.
            </CardDescription>
          </div>
          <Badge variant={model.artifact === "verified" ? "secondary" : "destructive"}>
            {model.artifact === "verified" ? <CircleCheck aria-hidden /> : <TriangleAlert aria-hidden />}
            {model.artifact === "verified" ? "Model file verified" : model.artifact === "missing" ? "Model file missing" : "Checksum mismatch"}
          </Badge>
        </div>
      </CardHeader>
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead className="pl-4">Version</TableHead>
            <TableHead>Status</TableHead>
            <TableHead className="text-right">MAE ({model.unit})</TableHead>
            <TableHead className="text-right">RMSE ({model.unit})</TableHead>
            <TableHead className="text-right">R²</TableHead>
            <TableHead className="pr-4 text-right">MAPE</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {model.versions.map((v) => (
            <TableRow key={v.version} className={cn(v.status === "live" && "bg-primary/[0.04]")}>
              <TableCell className="min-w-56 pl-4 align-top whitespace-normal">
                <div className="flex flex-col gap-0.5">
                  <span className="text-sm font-medium">
                    <span className="mr-1.5 font-mono">{v.version}</span>
                    {v.model}
                  </span>
                  <span className="text-[11px] text-muted-foreground">
                    {formatDate(v.date)}. {v.note}
                  </span>
                  <span className="text-[11px] text-muted-foreground">
                    Tested on {v.data}
                    {v.holdout.rows ? `, ${v.holdout.rows} rows` : ""}
                    {v.holdout.sizes ? ` / ${v.holdout.sizes} sizes` : ""}
                  </span>
                </div>
              </TableCell>
              <TableCell className="align-top">
                <VersionBadge status={v.status} />
              </TableCell>
              <MetricCells h={v.holdout} strong={v.status === "live"} />
            </TableRow>
          ))}
          {model.baseline && (
            <TableRow className="text-muted-foreground hover:bg-transparent">
              <TableCell className="pl-4 text-xs whitespace-normal">
                Simple rule: {model.baseline.model}
                <span className="block text-[11px]">Same rows as the live model</span>
              </TableCell>
              <TableCell>
                <Badge variant="outline">Baseline</Badge>
              </TableCell>
              <MetricCells h={model.baseline.holdout} />
            </TableRow>
          )}
        </TableBody>
      </Table>
      <CardContent className="flex items-start gap-2 border-t py-3 text-xs text-muted-foreground">
        <TriangleAlert aria-hidden className="mt-px size-3.5 shrink-0 text-accent" />
        {model.caveat}
      </CardContent>
    </Card>
  )
}
