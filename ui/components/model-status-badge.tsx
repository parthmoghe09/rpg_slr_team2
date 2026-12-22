import { Ban, CircleCheck, HardDrive, Power } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import type { ModelServingState } from "@/lib/model-display"

const STATES: Record<ModelServingState, { label: string; variant: "live" | "outline" | "secondary"; Icon: typeof CircleCheck }> = {
  live: { label: "Live", variant: "live", Icon: CircleCheck },
  selectable: { label: "Servable", variant: "outline", Icon: Power },
  "not-servable": { label: "Reference only", variant: "secondary", Icon: Ban },
  local: { label: "Browser-local", variant: "secondary", Icon: HardDrive },
}

/** Serving status of a registry model. Icon + text, never colour alone. */
export function ModelStatusBadge({ state, className }: { state: ModelServingState; className?: string }) {
  const { label, variant, Icon } = STATES[state]
  return (
    <Badge variant={variant} className={className}>
      <Icon aria-hidden />
      {label}
    </Badge>
  )
}
