import type { Metadata } from "next"
import { Table2 } from "lucide-react"

import { EmptyState } from "@/components/states/empty-state"

export const metadata: Metadata = { title: "Compare" }

export default function ComparePage() {
  return (
    <EmptyState
      icon={Table2}
      title="Nothing to compare yet"
      description="Add papers first, then compare their methods, datasets and findings side by side."
    />
  )
}
