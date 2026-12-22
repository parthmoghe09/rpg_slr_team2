"use client"

import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import type { DatasetRecord } from "@/lib/sample-data"
import { datasetRecordCount } from "@/lib/model-display"

const METRIC_ROWS: [string, (s: import("@/lib/csv-stats").StatSummary) => string][] = [
  ["Count", (s) => String(s.count)],
  ["Min", (s) => (s.min !== null ? s.min.toFixed(2) : "n/a")],
  ["Max", (s) => (s.max !== null ? s.max.toFixed(2) : "n/a")],
  ["Mean", (s) => (s.mean !== null ? s.mean.toFixed(2) : "n/a")],
  ["Q1", (s) => (s.q1 !== null ? s.q1.toFixed(2) : "n/a")],
  ["Q2", (s) => (s.q2 !== null ? s.q2.toFixed(2) : "n/a")],
  ["Q3", (s) => (s.q3 !== null ? s.q3.toFixed(2) : "n/a")],
  ["Mode", (s) => s.mode ?? "n/a"],
  ["Std Dev", (s) => (s.stddev !== null ? s.stddev.toFixed(2) : "n/a")],
  ["Variance", (s) => (s.variance !== null ? s.variance.toFixed(2) : "n/a")],
]

export function DatasetCompareMatrix({
  datasets,
  open,
  onOpenChange,
}: {
  datasets: DatasetRecord[]
  open: boolean
  onOpenChange: (v: boolean) => void
}) {
  const allColumns = Array.from(new Set(datasets.flatMap((d) => d.columns)))

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="flex h-[90vh] w-[95vw] max-w-none flex-col sm:max-w-none">
        <DialogHeader>
          <DialogTitle>Dataset Comparison Matrix</DialogTitle>
          <DialogDescription>Side-by-side technical comparison of {datasets.length} selected datasets.</DialogDescription>
        </DialogHeader>
        <div className="min-h-0 overflow-auto pr-1">
          <div className="mb-4 grid gap-3" style={{ gridTemplateColumns: `160px repeat(${datasets.length}, minmax(180px, 1fr))` }}>
            <div />
            {datasets.map((d) => (
              <div key={d.id} className="rounded-md border bg-sunken p-2.5">
                <p className="truncate font-mono text-xs font-semibold">{d.fileName}</p>
                <p className="truncate text-[11px] text-muted-foreground">{d.modelFileName}</p>
                <p className="font-mono text-[11px] text-muted-foreground tabular-nums">
                  {datasetRecordCount(d).toLocaleString("en-US")} records, {d.columns.length} columns
                </p>
              </div>
            ))}
          </div>

          {allColumns.map((col) => (
            <div key={col} className="mb-4">
              <p className="mb-1.5 font-mono text-xs font-semibold text-foreground">{col}</p>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="w-40">Metric</TableHead>
                    {datasets.map((d) => (
                      <TableHead key={d.id} className="text-right">
                        {d.fileName}
                      </TableHead>
                    ))}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {METRIC_ROWS.map(([label, getter]) => (
                    <TableRow key={label}>
                      <TableCell className="text-xs text-muted-foreground">{label}</TableCell>
                      {datasets.map((d) => (
                        <TableCell key={d.id} className="text-right font-mono text-xs tabular-nums">
                          {d.stats[col] ? getter(d.stats[col]) : "n/a"}
                        </TableCell>
                      ))}
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          ))}
        </div>
      </DialogContent>
    </Dialog>
  )
}
