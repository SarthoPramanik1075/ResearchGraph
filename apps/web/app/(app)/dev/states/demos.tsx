"use client"

import { useState } from "react"

import { ErrorState } from "@/components/states/error-state"
import { Button } from "@/components/ui/button"

export function ErrorDemo() {
  const [retries, setRetries] = useState(0)

  return (
    <>
      <ErrorState
        title="Example error"
        description="An error state says what failed and offers a retry."
        onRetry={() => setRetries(retries + 1)}
      />
      <p className="text-center text-sm text-muted-foreground">
        Retry pressed: {retries}
      </p>
    </>
  )
}

export function CrashDemo() {
  const [crashed, setCrashed] = useState(false)
  // A real error, to prove that error.tsx catches it and can recover.
  if (crashed) throw new Error("Test crash from /dev/states")

  return (
    <Button
      variant="outline"
      className="self-center"
      onClick={() => setCrashed(true)}
    >
      Crash this page
    </Button>
  )
}
