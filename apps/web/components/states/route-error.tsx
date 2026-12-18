"use client"

import { ErrorState } from "@/components/states/error-state"

/** What Next.js passes to every error.tsx file. */
export type RouteErrorProps = {
  error: unknown
  retry: () => void
}

export function RouteError({ error, retry }: RouteErrorProps) {
  // In production Next.js hides server error messages from the browser and
  // sends a "digest" id instead, which also appears in the server logs.
  const reference =
    error instanceof Error && "digest" in error
      ? String(error.digest)
      : undefined

  return (
    <ErrorState
      title="This page didn't load"
      description="Something went wrong on our side. Try again, or come back in a few minutes."
      onRetry={retry}
      reference={reference}
    />
  )
}
