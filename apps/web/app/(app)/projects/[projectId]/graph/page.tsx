import type { Metadata } from "next"
import Link from "next/link"
import { Waypoints } from "lucide-react"

import { GraphView } from "@/components/graph/graph-view"
import { EmptyState } from "@/components/states/empty-state"
import { Button } from "@/components/ui/button"
import { redirectIfSignedOut } from "@/lib/api"
import { getGraph } from "@/lib/graph"
import type { ProjectGraph } from "@/lib/paper-format"

export const metadata: Metadata = { title: "Graph" }

type Props = { params: Promise<{ projectId: string }> }

export default async function GraphPage({ params }: Props) {
  const { projectId } = await params

  let graph: ProjectGraph
  try {
    graph = await getGraph(projectId)
  } catch (error) {
    redirectIfSignedOut(error)
    throw error // shown by error.tsx, with a "Try again" button
  }

  if (graph.nodes.length === 0)
    return (
      <EmptyState
        icon={Waypoints}
        title="No graph yet"
        description={
          graph.papers_without_names > 0
            ? "Your papers have fields, but no model, dataset or metric names yet. Add names on a paper's page, or process more papers."
            : "The graph links papers through the models, datasets and metrics they use. Add papers with a PDF and let them be read and extracted."
        }
        action={
          <Button asChild>
            <Link href={`/projects/${projectId}/papers`}>Go to Papers</Link>
          </Button>
        }
      />
    )

  return <GraphView projectId={projectId} graph={graph} />
}
