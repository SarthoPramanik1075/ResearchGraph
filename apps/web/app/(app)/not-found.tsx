import type { Metadata } from "next"

import { NotFoundState } from "@/components/states/not-found-state"

export const metadata: Metadata = { title: "Page not found" }

// Shown when a page inside the app calls notFound(), such as for a project
// that doesn't exist.
export default function AppNotFound() {
  return <NotFoundState />
}
