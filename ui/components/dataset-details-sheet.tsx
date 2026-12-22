"use client"

import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet"
import { Badge } from "@/components/ui/badge"
import { StatTable, DistinctValueTable } from "@/components/stat-table"
import type { DatasetRecord } from "@/lib/sample-data"

export function DatasetDetailsSheet({ dataset, trigger }: { dataset: DatasetRecord; trigger: React.ReactNode }) {
  return (
    <Sheet>
      <SheetTrigger render={trigger as React.ReactElement} />
      <SheetContent side="top" className="h-[85vh] gap-0 overflow-y-auto sm:max-w-none">
        <SheetHeader className="border-b px-5 py-4">
          <SheetTitle className="font-mono text-lg font-semibold">{dataset.fileName}</SheetTitle>
          <SheetDescription>Feature list and column-wise statistical distribution.</SheetDescription>
        </SheetHeader>
        <div className="mx-auto flex w-full max-w-[1600px] flex-col gap-7 px-5 py-5">
          <div>
            <h3 className="mb-2.5 text-xs font-semibold">Feature list ({dataset.columns.length})</h3>
            <div className="flex flex-wrap gap-1.5">
              {dataset.columns.map((c) => (
                <Badge key={c} variant="secondary" className="font-mono">
                  {c}
                </Badge>
              ))}
            </div>
          </div>

          <div>
            <h3 className="mb-2.5 text-xs font-semibold">Feature-wise statistics</h3>
            <StatTable stats={dataset.stats} />
          </div>

          <div>
            <h3 className="mb-2.5 text-xs font-semibold">Distinct value counts (top 25 per column)</h3>
            <DistinctValueTable stats={dataset.stats} />
          </div>
        </div>
      </SheetContent>
    </Sheet>
  )
}
