"use client"

import { CircleCheck, Loader2, RefreshCw, Unplug } from "lucide-react"
import { SidebarTrigger } from "@/components/ui/sidebar"
import { Separator } from "@/components/ui/separator"
import { Button } from "@/components/ui/button"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { ThemeToggle } from "@/components/theme-toggle"
import { useAppStore } from "@/lib/store"
import { liveModel, modelName } from "@/lib/model-display"

/** Which model the API is serving, or why it is unavailable. Read-only view of store state. */
function ServingStatus() {
  const backendStatus = useAppStore((s) => s.backendStatus)
  const models = useAppStore((s) => s.models)
  const telemetry = useAppStore((s) => s.telemetry)
  const syncFromBackend = useAppStore((s) => s.syncFromBackend)
  const live = liveModel(models)

  if (backendStatus === "offline") {
    return (
      <div role="status" className="flex items-center gap-2 rounded-md border border-destructive/40 bg-destructive/10 py-1 pr-1 pl-2 text-xs">
        <Unplug aria-hidden className="size-3.5 text-destructive" />
        <span className="font-medium">SLR API offline</span>
        <Button size="xs" variant="ghost" onClick={() => syncFromBackend()} aria-label="Retry connection to the SLR API">
          <RefreshCw aria-hidden />
          Retry
        </Button>
      </div>
    )
  }

  if (backendStatus === "checking" && !telemetry) {
    return (
      <div role="status" className="flex items-center gap-2 text-xs text-muted-foreground">
        <Loader2 aria-hidden className="size-3.5 animate-spin" />
        <span>Connecting to SLR API</span>
      </div>
    )
  }

  if (!live) return null

  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <div
          role="status"
          tabIndex={0}
          className="flex min-w-0 items-center gap-2 rounded-md border border-border bg-card py-1 pr-2.5 pl-2 text-xs shadow-panel outline-none focus-visible:ring-3 focus-visible:ring-ring/40"
        >
          <CircleCheck aria-hidden className="size-3.5 shrink-0 text-primary" />
          <span className="hidden text-muted-foreground lg:inline">Live model</span>
          <span className="truncate font-medium text-foreground">{modelName(live)}</span>
        </div>
      </TooltipTrigger>
      <TooltipContent side="bottom" align="end">
        {telemetry ? `${telemetry.activeModel}. Benchmark MAPE ${telemetry.mapeBenchmark}.` : modelName(live)}
      </TooltipContent>
    </Tooltip>
  )
}

export function SiteHeader({
  title,
  description,
  showServingStatus = true,
}: {
  title: string
  description?: string
  /** The status badge describes the SLR model; panes for other models hide it. */
  showServingStatus?: boolean
}) {
  return (
    <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between gap-3 border-b border-border bg-background px-3 md:px-5">
      <div className="flex min-w-0 items-center gap-2">
        <SidebarTrigger className="-ml-1" />
        <Separator orientation="vertical" className="mr-1.5 h-5 bg-border" />
        <div className="flex min-w-0 flex-col">
          <h1 className="truncate text-[15px] leading-tight font-semibold tracking-[-0.01em] text-foreground">{title}</h1>
          {description && (
            <p className="hidden truncate text-xs leading-tight text-muted-foreground sm:block">{description}</p>
          )}
        </div>
      </div>
      <div className="flex min-w-0 shrink-0 items-center gap-2">
        {showServingStatus && (
          <div className="min-w-0 max-w-[46vw] sm:max-w-none">
            <ServingStatus />
          </div>
        )}
        <ThemeToggle />
      </div>
    </header>
  )
}
