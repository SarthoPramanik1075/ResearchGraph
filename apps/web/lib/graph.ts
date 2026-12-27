import { apiJson } from "@/lib/api"
import type { ProjectGraph } from "@/lib/paper-format"

/** Rebuilds the project's graph from its items, then returns it. */
export function getGraph(projectId: string) {
  return apiJson<ProjectGraph>(
    `/projects/${encodeURIComponent(projectId)}/graph`
  )
}
