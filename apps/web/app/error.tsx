"use client"

import {
  RouteError,
  type RouteErrorProps,
} from "@/components/states/route-error"

// Catches errors that happen outside the app shell, or in the shell itself.
export default function RootError(props: RouteErrorProps) {
  return (
    <main className="flex min-h-svh">
      <RouteError {...props} />
    </main>
  )
}
