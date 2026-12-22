"use client"

import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, XAxis, YAxis } from "recharts"
import { ChartContainer, ChartTooltip, type ChartConfig } from "@/components/ui/chart"
import { useReducedMotion } from "@/hooks/use-reduced-motion"
import { formatNumber, formatSigned } from "@/lib/model-display"

export interface BaselineVsSimDatum {
  name: string
  baseline: number
  simulated: number
  unit?: string
}

const config: ChartConfig = {
  change: { label: "Change from baseline", color: "var(--data-up)" },
}

/**
 * Baseline vs simulation as % change per parameter. Parameters have different units (mm, psi, %),
 * so raw values on one axis would hide the change; the baseline is the zero line.
 */
export function BaselineVsSimulationChart({ data }: { data: BaselineVsSimDatum[] }) {
  const reduceMotion = useReducedMotion()
  const rows = data.map((d) => ({
    ...d,
    change: d.baseline !== 0 ? ((d.simulated - d.baseline) / Math.abs(d.baseline)) * 100 : 0,
  }))
  const changed = rows.filter((r) => Math.abs(r.change) > 1e-9)
  const height = Math.max(180, rows.length * 24 + 32)

  return (
    <div className="relative">
      <ChartContainer
        config={config}
        className="aspect-auto w-full"
        style={{ height }}
        role="img"
        aria-label={
          changed.length
            ? `Change from baseline: ${changed.map((r) => `${r.name} ${formatSigned(r.change, 1)}%`).join(", ")}.`
            : "No parameter differs from the baseline."
        }
      >
        <BarChart data={rows} layout="vertical" margin={{ left: 4, right: 16, top: 4, bottom: 4 }} barCategoryGap={5}>
          <CartesianGrid horizontal={false} strokeDasharray="2 4" />
          <XAxis
            type="number"
            domain={[-15, 15]}
            ticks={[-15, -10, -5, 0, 5, 10, 15]}
            tickLine={false}
            axisLine={false}
            tick={{ fontSize: 11 }}
            tickFormatter={(v: number) => `${v > 0 ? "+" : ""}${v}%`}
            allowDataOverflow
          />
          <YAxis type="category" dataKey="name" tickLine={false} axisLine={false} width={140} tick={{ fontSize: 11 }} interval={0} />
          <ReferenceLine x={0} stroke="var(--muted-foreground)" strokeOpacity={0.7} />
          <ChartTooltip
            cursor={{ fill: "var(--muted)", opacity: 0.5 }}
            content={({ active, payload }) => {
              const p = active && payload?.length ? (payload[0].payload as (typeof rows)[number]) : null
              if (!p) return null
              return (
                <div className="grid gap-1 rounded-lg border border-border bg-popover px-2.5 py-1.5 text-xs text-popover-foreground shadow-overlay">
                  <span className="font-medium">{p.name}</span>
                  <span className="font-mono text-muted-foreground tabular-nums">
                    {formatNumber(p.baseline)} to {formatNumber(p.simulated)} {p.unit ?? ""}
                  </span>
                  <span className="font-mono tabular-nums">{formatSigned(p.change, 1)}%</span>
                </div>
              )
            }}
          />
          <Bar dataKey="change" radius={2} isAnimationActive={!reduceMotion} animationDuration={220} animationEasing="ease-out">
            {rows.map((r) => (
              <Cell key={r.name} fill={r.change >= 0 ? "var(--data-up)" : "var(--data-down)"} />
            ))}
          </Bar>
        </BarChart>
      </ChartContainer>
      {changed.length === 0 && (
        <p className="pointer-events-none absolute inset-x-0 top-1/2 -translate-y-1/2 text-center text-xs text-muted-foreground">
          Move a slider to compare against the baseline.
        </p>
      )}
    </div>
  )
}
