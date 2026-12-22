"use client"

import * as React from "react"
import { flushSync } from "react-dom"
import { Moon, Sun } from "lucide-react"
import { useTheme } from "next-themes"
import { Button } from "@/components/ui/button"

export function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme()
  const [mounted, setMounted] = React.useState(false)

  React.useEffect(() => {
    setMounted(true)
  }, [])

  if (!mounted) {
    return (
      <Button variant="ghost" size="icon" className="size-8 rounded-md border border-border" disabled>
        <Sun className="size-4 opacity-0" />
        <span className="sr-only">Toggle theme</span>
      </Button>
    )
  }

  // resolvedTheme reflects "system" too, so the first click always flips what is on screen.
  const isDark = resolvedTheme === "dark"
  const next = isDark ? "light" : "dark"

  function toggle() {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches
    if (reduce || !("startViewTransition" in document)) {
      setTheme(next)
      return
    }
    // One 200ms crossfade of the whole page (see globals.css) instead of per-element colour transitions.
    document.startViewTransition(() => {
      flushSync(() => setTheme(next))
    })
  }

  return (
    <Button
      variant="outline"
      size="icon"
      onClick={toggle}
      className="size-8 rounded-md"
      title={`Switch to ${next} theme`}
      aria-label={`Switch to ${next} theme`}
    >
      <Sun aria-hidden className="size-4 dark:hidden" />
      <Moon aria-hidden className="hidden size-4 dark:block" />
    </Button>
  )
}
