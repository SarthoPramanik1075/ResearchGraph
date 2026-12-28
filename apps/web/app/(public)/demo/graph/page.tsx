import type { Metadata } from "next"
import { Waypoints } from "lucide-react"

import { GraphView } from "@/components/graph/graph-view"
import { EmptyState } from "@/components/states/empty-state"
import { getDemo, getDemoGraph } from "@/lib/demo"

import { loadDemoEntity, loadDemoMethod } from "./actions"

export const metadata: Metadata = { title: "Graph" }

export default async function DemoGraphPage() {
  const [demo, graph] = await Promise.all([getDemo(), getDemoGraph()])
  if (graph.nodes.length === 0)
    return (
      <EmptyState
        icon={Waypoints}
        title="No graph yet"
        description="The demo's graph appears once its papers have been read."
      />
    )
  return (
    <GraphView
      projectId={demo.project.id}
      graph={graph}
      loaders={{ loadEntity: loadDemoEntity, loadMethod: loadDemoMethod }}
    />
  )
}
