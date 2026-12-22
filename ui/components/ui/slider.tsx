import { Slider as SliderPrimitive } from "@base-ui/react/slider"
import { cn } from "cn"

// Thumb diameter in px. With thumbAlignment="edge" the thumb centre travels from THUMB/2 to
// width - THUMB/2, so the custom origin fill below uses the same inset to stay aligned.
const THUMB = 16

function Slider({
  className,
  defaultValue,
  value,
  min = 0,
  max = 100,
  onValueChange,
  origin,
  thumbLabel,
  getThumbValueText,
  ...props
}: SliderPrimitive.Root.Props & {
  onValueChange?: (value: any, event?: any) => void
  /** Fill from this value instead of from `min` (e.g. 0 for a ±% control), with a tick at the origin. */
  origin?: number
  /** Accessible name for the thumb. */
  thumbLabel?: string
  getThumbValueText?: (formattedValue: string, value: number, index: number) => string
}) {
  const _values = Array.isArray(value)
    ? value
    : typeof value === "number"
      ? [value]
      : Array.isArray(defaultValue)
        ? defaultValue
        : typeof defaultValue === "number"
          ? [defaultValue]
          : [min, max]

  const span = max - min || 1
  const toFraction = (v: number) => Math.min(1, Math.max(0, (v - min) / span))
  const originFraction = origin !== undefined ? toFraction(origin) : null
  const valueFraction = toFraction(Number(_values[0] ?? min))
  const fillStart = originFraction !== null ? Math.min(originFraction, valueFraction) : 0
  const fillSize = originFraction !== null ? Math.abs(valueFraction - originFraction) : 0
  const along = (f: number) => `calc(${THUMB / 2}px + (100% - ${THUMB}px) * ${f})`

  return (
    <SliderPrimitive.Root
      className={cn("data-horizontal:w-full data-vertical:h-full", className)}
      data-slot="slider"
      defaultValue={defaultValue}
      value={value}
      min={min}
      max={max}
      onValueChange={onValueChange}
      thumbAlignment="edge"
      {...props}
    >
      <SliderPrimitive.Control className="relative flex w-full touch-none items-center py-1.5 select-none data-disabled:opacity-50 data-vertical:h-full data-vertical:min-h-40 data-vertical:w-auto data-vertical:flex-col">
        <SliderPrimitive.Track
          data-slot="slider-track"
          className="relative grow overflow-hidden rounded-full bg-input/70 select-none data-horizontal:h-1 data-horizontal:w-full data-vertical:h-full data-vertical:w-1"
        >
          {originFraction === null ? (
            <SliderPrimitive.Indicator
              data-slot="slider-range"
              className="bg-accent select-none data-horizontal:h-full data-vertical:w-full"
            />
          ) : (
            <span
              aria-hidden
              data-slot="slider-range"
              className="absolute inset-y-0 bg-accent"
              style={{ left: along(fillStart), width: `calc((100% - ${THUMB}px) * ${fillSize})` }}
            />
          )}
        </SliderPrimitive.Track>
        {originFraction !== null && (
          <span
            aria-hidden
            className="pointer-events-none absolute top-1/2 h-3 w-px -translate-x-1/2 -translate-y-1/2 bg-muted-foreground/70"
            style={{ left: along(originFraction) }}
          />
        )}
        {Array.from({ length: _values.length }, (_, index) => (
          <SliderPrimitive.Thumb
            data-slot="slider-thumb"
            key={index}
            getAriaLabel={thumbLabel ? () => thumbLabel : undefined}
            getAriaValueText={getThumbValueText}
            className="relative block size-4 shrink-0 cursor-grab rounded-full border-2 border-accent bg-card shadow-panel ring-accent/35 transition-[box-shadow] duration-150 ease-snap select-none hover:ring-4 focus-visible:ring-4 focus-visible:outline-hidden active:cursor-grabbing disabled:pointer-events-none disabled:opacity-50"
          />
        ))}
      </SliderPrimitive.Control>
    </SliderPrimitive.Root>
  )
}

export { Slider }
