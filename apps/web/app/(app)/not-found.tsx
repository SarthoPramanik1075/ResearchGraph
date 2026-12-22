import type { Metadata } from "next"

import { NotFoundState } from "@/components/states/not-found-state"

export const metadata: Metadata = { title: "Page not found" }

// Shown when a page inside the app calls notFound(). Missing projects draw
// their own message instead: see projects/[projectId]/layout.tsx.
export default function AppNotFound() {
  return <NotFoundState />
}
