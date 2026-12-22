"use client"

import { Bar, BarChart, CartesianGrid, Cell, LabelList, ReferenceLine, XAxis, YAxis } from "recharts"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { useReducedMotion } from "@/hooks/use-reduced-motion"
import { formatSigned } from "@/lib/model-display"

export interface ContributionDatum {
  id: string
  name: string
  value: number
}

const config: ChartConfig = {
  value: { label: "Contribution (mm)", color: "var(--data-up)" },
}

/** Diverging TreeSHAP bars: orange raises the predicted SLR, blue lowers it; position also encodes sign. */
export function FeatureContributionChart({
  data,
  unit = "mm",
  subject = "SLR",
}: {
  data: ContributionDatum[]
  unit?: string
  subject?: string
}) {
  const reduceMotion = useReducedMotion()
  const sorted = [...data].sort((a, b) => Math.abs(b.value) - Math.abs(a.value))
  const height = Math.max(160, sorted.length * 26 + 28)
  const summary = sorted
    .slice(0, 3)
    .map((d) => `${d.name} ${formatSigned(d.value)} ${unit}`)
    .join(", ")

  return (
    <ChartContainer
      config={config}
      className="aspect-auto w-full"
      style={{ height }}
      role="img"
      aria-label={`Feature contributions to predicted ${subject}. Largest: ${summary}.`}
    >
      <BarChart data={sorted} layout="vertical" margin={{ left: 4, right: 44, top: 4, bottom: 4 }} barCategoryGap={5}>
        <CartesianGrid horizontal={false} strokeDasharray="2 4" />
        <XAxis type="number" tickLine={false} axisLine={false} tick={{ fontSize: 11 }} tickFormatter={(v: number) => `${v}`} />
        <YAxis type="category" dataKey="name" tickLine={false} axisLine={false} width={136} tick={{ fontSize: 11 }} interval={0} />
        <ReferenceLine x={0} stroke="var(--muted-foreground)" strokeOpacity={0.6} />
        <ChartTooltip
          cursor={{ fill: "var(--muted)", opacity: 0.5 }}
          content={<ChartTooltipContent hideIndicator formatter={(v) => <span className="font-mono tabular-nums">{formatSigned(Number(v), 3)} {unit}</span>} />}
        />
        <Bar
          dataKey="value"
          radius={2}
          isAnimationActive={!reduceMotion}
          animationDuration={260}
          animationEasing="ease-out"
        >
          {sorted.map((d) => (
            <Cell key={d.id} fill={d.value >= 0 ? "var(--data-up)" : "var(--data-down)"} />
          ))}
          <LabelList
            dataKey="value"
            // Bars grow left for negative values; anchor every label just right of the bar's outer end
            // (or of the zero line for negative bars) so labels never collide with the axis names.
            content={(props) => {
              const x = Number(props.x ?? 0)
              const y = Number(props.y ?? 0)
              const width = Number(props.width ?? 0)
              const height = Number(props.height ?? 0)
              const v = Number(props.value ?? 0)
              const anchor = v >= 0 ? x + width + 4 : Math.max(x, x + width) + 4
              return (
                <text x={anchor} y={y + height / 2} dy="0.35em" className="fill-foreground font-mono text-[11px]">
                  {formatSigned(v)}
                </text>
              )
            }}
          />
        </Bar>
      </BarChart>
    </ChartContainer>
  )
}
