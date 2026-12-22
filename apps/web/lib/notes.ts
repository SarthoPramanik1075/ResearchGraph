import { apiJson } from "@/lib/api"

export type Note = {
  id: string
  project_id: string
  title: string
  body: string
  tags: string[]
  created_at: string
  updated_at: string
}

export function getNotes(projectId: string) {
  return apiJson<Note[]>(`/projects/${encodeURIComponent(projectId)}/notes`)
}
