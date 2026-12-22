"use client"

import { useState } from "react"
import { CircleCheck, Eye, FileStack, HardDrive, Info, Trash2 } from "lucide-react"
import { SiteHeader } from "@/components/site-header"
import { Card } from "@/components/ui/card"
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
import { DatasetPreviewDialog } from "@/components/dataset-preview-dialog"
import { DatasetDetailsSheet } from "@/components/dataset-details-sheet"
import { UploadDatasetDialog } from "@/components/upload-dataset-dialog"
import { DatasetCompareMatrix } from "@/components/dataset-compare-matrix"
import { useAppStore } from "@/lib/store"
import type { UserRole } from "@/lib/sample-data"
import { datasetRecordCount, formatDate, isLocalDataset, isSlrDataset, modelName } from "@/lib/model-display"
import { cn } from "@/lib/utils"
import { toast } from "sonner"

const MAX_COMPARE = 4

const TASKS = ["All", "SLR", "Deflection", "Endurance"] as const

const STATUS_LABEL = { current: "In use", reference: "Reference", source: "Source" } as const

export function DataVersioningView({ role }: { role: UserRole }) {
  const auth = useAppStore((s) => s.auth)
  const datasets = useAppStore((s) => s.datasets)
  const models = useAppStore((s) => s.models)
  const removeDataset = useAppStore((s) => s.removeDataset)

  const [task, setTask] = useState<(typeof TASKS)[number]>("All")
  const shown = datasets.filter((d) => task === "All" || (task === "SLR" ? isSlrDataset(d) : d.task === task))
  const [selected, setSelected] = useState<string[]>([])
  const [compareOpen, setCompareOpen] = useState(false)

  function toggleSelect(id: string) {
    setSelected((prev) => {
      if (prev.includes(id)) return prev.filter((s) => s !== id)
      if (prev.length >= MAX_COMPARE) {
        toast.error(`You can compare up to ${MAX_COMPARE} datasets at once.`)
        return prev
      }
      return [...prev, id]
    })
  }

  const selectedDatasets = datasets.filter((d) => selected.includes(d.id))

  return (
    <div className="flex flex-1 flex-col">
      <SiteHeader title="Data Versioning" description="Datasets behind every prediction model" showServingStatus={false} />
      <div className="mx-auto flex w-full max-w-[1600px] flex-1 flex-col gap-5 p-4 md:p-6">
        <div role="group" aria-label="Filter by prediction task" className="flex flex-wrap gap-2">
          {TASKS.map((t) => (
            <Button key={t} size="sm" variant={task === t ? "secondary" : "ghost"} aria-pressed={task === t} onClick={() => setTask(t)}>
              {t}
            </Button>
          ))}
        </div>
        <Card className="gap-0 py-0">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-3">
            <div className="flex flex-col gap-0.5">
              <h2 className="text-[15px] font-semibold tracking-[-0.005em]">Datasets</h2>
              <p className="text-xs text-muted-foreground">
                {shown.length} of {datasets.length} dataset{datasets.length === 1 ? "" : "s"} shown. Select up to {MAX_COMPARE} to compare.
              </p>
            </div>
            <div className="flex items-center gap-2">
              {selected.length >= 2 && (
                <Button size="sm" variant="secondary" onClick={() => setCompareOpen(true)}>
                  <FileStack className="size-4" />
                  Compare Selected ({selected.length})
                </Button>
              )}
              <UploadDatasetDialog />
            </div>
          </div>

          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead className="w-10 pl-4">
                  <span className="sr-only">Compare</span>
                </TableHead>
                <TableHead>Dataset</TableHead>
                <TableHead className="text-right">Records</TableHead>
                <TableHead className="text-right">Columns</TableHead>
                <TableHead>Added</TableHead>
                <TableHead className="pr-4 text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {shown.map((d) => {
                const local = isLocalDataset(d)
                const usedBy = models.filter((m) => m.datasetId === d.id && m.servable !== undefined)
                const used = d.usedBy ?? usedBy.map((m) => ({ name: modelName(m), live: Boolean(m.isSelected) }))
                const liveHere = used.some((m) => m.live)
                return (
                  <TableRow
                    key={d.id}
                    data-state={selected.includes(d.id) ? "selected" : undefined}
                    className={cn(liveHere && "bg-primary/[0.04]")}
                  >
                    <TableCell className="pl-4 align-top">
                      <Checkbox
                        className="mt-0.5"
                        checked={selected.includes(d.id)}
                        onCheckedChange={() => toggleSelect(d.id)}
                        aria-label={`Select ${d.fileName} for comparison`}
                      />
                    </TableCell>
                    <TableCell className="max-w-[420px] min-w-64 align-top">
                      <div className="flex min-w-0 flex-col gap-1">
                        <span className="truncate font-mono text-sm font-medium text-foreground" title={d.fileName}>
                          {d.fileName}
                        </span>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="truncate text-xs text-muted-foreground">{d.modelFileName}</span>
                          {local && (
                            <Badge variant="secondary">
                              <HardDrive aria-hidden />
                              Browser-local
                            </Badge>
                          )}
                        </div>
                        {d.note && <span className="text-[11px] whitespace-normal text-muted-foreground">{d.note}</span>}
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge variant="outline">{d.task ?? "SLR"}</Badge>
                          {d.status && <Badge variant={d.status === "current" ? "secondary" : "outline"}>{STATUS_LABEL[d.status]}</Badge>}
                        </div>
                        {used.length > 0 && (
                          <ul aria-label="Used by models" className="flex flex-wrap gap-1.5">
                            {used.map((m) => (
                              <li key={m.name}>
                                {m.live ? (
                                  <Badge variant="live">
                                    <CircleCheck aria-hidden />
                                    {m.name} (live)
                                  </Badge>
                                ) : (
                                  <Badge variant="outline">{m.name}</Badge>
                                )}
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    </TableCell>
                    <TableCell className="text-right align-top font-mono text-xs tabular-nums">
                      {datasetRecordCount(d).toLocaleString("en-US")}
                    </TableCell>
                    <TableCell className="text-right align-top font-mono text-xs tabular-nums">{d.columns.length}</TableCell>
                    <TableCell className="align-top text-xs text-muted-foreground">{formatDate(d.uploadedAt)}</TableCell>
                    <TableCell className="pr-4 align-top">
                      <div className="flex items-center justify-end gap-1.5">
                        <DatasetPreviewDialog
                          dataset={d}
                          trigger={
                            <Button size="sm" variant="ghost" aria-label={`Preview ${d.fileName}`}>
                              <Eye className="size-3.5" />
                              <span className="hidden xl:inline">Preview</span>
                            </Button>
                          }
                        />
                        <DatasetDetailsSheet
                          dataset={d}
                          trigger={
                            <Button size="sm" variant="ghost" aria-label={`Details for ${d.fileName}`}>
                              <Info className="size-3.5" />
                              <span className="hidden xl:inline">Details</span>
                            </Button>
                          }
                        />
                        <AlertDialog>
                          <AlertDialogTrigger asChild>
                            <Button
                              size="icon"
                              variant="ghost"
                              className="size-7 shrink-0 text-destructive hover:bg-destructive/10 hover:text-destructive"
                              aria-label={`Remove ${d.fileName}`}
                            >
                              <Trash2 className="size-3.5" />
                            </Button>
                          </AlertDialogTrigger>
                          <AlertDialogContent>
                            <AlertDialogHeader>
                              <AlertDialogTitle>Remove {d.fileName}?</AlertDialogTitle>
                              <AlertDialogDescription>
                                This removes the dataset from the list in this browser session. Files in the repository and
                                the API are not changed.
                              </AlertDialogDescription>
                            </AlertDialogHeader>
                            <AlertDialogFooter>
                              <AlertDialogCancel>Cancel</AlertDialogCancel>
                              <AlertDialogAction variant="destructive" onClick={() => auth && removeDataset(d.id, auth)}>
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
              {datasets.length === 0 && (
                <TableRow className="hover:bg-transparent">
                  <TableCell colSpan={6} className="py-10 text-center text-sm text-muted-foreground">
                    No datasets loaded. They are read from the SLR API when it is reachable.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </Card>
        <p className="text-xs text-muted-foreground">
          Records are counted from each file's column statistics. Preview shows the first rows the API returns. In use: a live
          model is trained on it. Reference: kept, no longer the training source. Source: the original data.
        </p>
      </div>

      <DatasetCompareMatrix datasets={selectedDatasets} open={compareOpen} onOpenChange={setCompareOpen} />
    </div>
  )
}
