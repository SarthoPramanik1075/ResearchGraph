import type { Metadata } from "next"
import { Waypoints } from "lucide-react"

import { EmptyState } from "@/components/states/empty-state"

export const metadata: Metadata = { title: "Graph" }

export default function GraphPage() {
  return (
    <EmptyState
      icon={Waypoints}
      title="No graph yet"
      description="The graph will connect your papers through shared methods, models, datasets and metrics."
    />
  )
}
