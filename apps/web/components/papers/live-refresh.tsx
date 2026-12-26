"use client"

import { useEffect } from "react"
import { useRouter } from "next/navigation"

const EVERY_MS = 5_000

/**
 * While `active`, reloads the page's data every 5 seconds, so statuses move on
 * by themselves. Keeps what's on screen (such as the filter). Pauses while the
 * tab is hidden, so a forgotten tab doesn't keep the free server busy.
 */
export function LiveRefresh({ active }: { active: boolean }) {
  const router = useRouter()

  useEffect(() => {
    if (!active) return
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") router.refresh()
    }, EVERY_MS)
    const onVisible = () => {
      if (document.visibilityState === "visible") router.refresh()
    }
    document.addEventListener("visibilitychange", onVisible)
    return () => {
      clearInterval(timer)
      document.removeEventListener("visibilitychange", onVisible)
    }
  }, [active, router])

  return null
}
