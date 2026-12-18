import type { Metadata } from "next"

import { NotFoundState } from "@/components/states/not-found-state"

export const metadata: Metadata = { title: "Page not found" }

// Shown for any address that doesn't match a page.
export default function RootNotFound() {
  return (
    <main className="flex min-h-svh">
      <NotFoundState />
    </main>
  )
}
