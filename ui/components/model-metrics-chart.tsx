"use client"

import { Bar, BarChart, CartesianGrid, LabelList, RadialBar, RadialBarChart, PolarAngleAxis, XAxis, YAxis } from "recharts"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { useReducedMotion } from "@/hooks/use-reduced-motion"
import type { ModelMetrics } from "@/lib/sample-data"

const errorConfig: ChartConfig = {
  value: { label: "mm", color: "var(--chart-1)" },
}

/** MAE and RMSE share a unit (mm), so they share an axis; MAPE (%) is shown as a number by the caller. */
export function ModelErrorMetricsChart({ metrics }: { metrics: ModelMetrics }) {
  const reduceMotion = useReducedMotion()
  const data = [
    { name: "MAE", value: metrics.mae },
    { name: "RMSE", value: metrics.rmse },
  ]
  return (
    <ChartContainer
      config={errorConfig}
      className="aspect-auto h-[140px] w-full"
      role="img"
      aria-label={`MAE ${metrics.mae.toFixed(2)} mm, RMSE ${metrics.rmse.toFixed(2)} mm`}
    >
      <BarChart data={data} layout="vertical" margin={{ left: 4, right: 56, top: 4, bottom: 4 }} barCategoryGap={10}>
        <CartesianGrid horizontal={false} strokeDasharray="2 4" />
        <XAxis type="number" tickLine={false} axisLine={false} tick={{ fontSize: 11 }} unit=" mm" />
        <YAxis type="category" dataKey="name" tickLine={false} axisLine={false} width={44} tick={{ fontSize: 11 }} />
        <ChartTooltip cursor={{ fill: "var(--muted)", opacity: 0.5 }} content={<ChartTooltipContent hideIndicator />} />
        <Bar dataKey="value" fill="var(--color-value)" radius={2} isAnimationActive={!reduceMotion} animationDuration={240}>
          <LabelList
            dataKey="value"
            position="right"
            formatter={(v) => (typeof v === "number" ? `${v.toFixed(2)} mm` : String(v ?? ""))}
            className="fill-foreground font-mono text-[11px]"
          />
        </Bar>
      </BarChart>
    </ChartContainer>
  )
}

export function ModelR2Gauge({ r2 }: { r2: number }) {
  const reduceMotion = useReducedMotion()
  const data = [{ name: "R²", value: r2 * 100, fill: "var(--chart-1)" }]
  return (
    <ChartContainer
      config={{ value: { label: "R²", color: "var(--chart-1)" } }}
      className="mx-auto h-[140px] w-[140px]"
      role="img"
      aria-label={`R squared ${r2.toFixed(4)}`}
    >
      <RadialBarChart data={data} startAngle={90} endAngle={-270} innerRadius={46} outerRadius={62}>
        <PolarAngleAxis type="number" domain={[0, 100]} angleAxisId={0} tick={false} />
        <RadialBar dataKey="value" cornerRadius={4} background isAnimationActive={!reduceMotion} animationDuration={300} />
      </RadialBarChart>
    </ChartContainer>
  )
}
