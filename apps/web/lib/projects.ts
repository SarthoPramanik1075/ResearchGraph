import { cache } from "react"

import { apiJson } from "@/lib/api"

export type Project = {
  id: string
  name: string
  description: string
  paper_count: number
  created_at: string
  updated_at: string
}

// cache() makes the sidebar and the page share one request per page load.
export const getProjects = cache(() => apiJson<Project[]>("/projects"))

export const getProject = cache((id: string) =>
  apiJson<Project>(`/projects/${encodeURIComponent(id)}`)
)
