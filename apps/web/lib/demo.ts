import { connection } from "next/server"

import { apiFetch } from "@/lib/api"
import type {
  Comparison,
  EntityDetail,
  Item,
  Paper,
  ProjectGraph,
} from "@/lib/paper-format"

// The public demo project, read without signing in (API: /demo routes, read-only).

export type Demo = {
  project: { id: string; name: string; description: string }
  papers: Paper[]
}

async function publicJson<T>(path: string): Promise<T> {
  // Read on each visit, never while building: the demo changes without a deploy.
  await connection()
  const response = await apiFetch(path, {}, null)
  return (await response.json()) as T
}

const id = encodeURIComponent

export const getDemo = () => publicJson<Demo>("/demo")
export const getDemoPaper = (paperId: string) =>
  publicJson<Paper>(`/demo/papers/${id(paperId)}`)
export const getDemoItems = (paperId: string) =>
  publicJson<Item[]>(`/demo/papers/${id(paperId)}/items`)
export const getDemoPdfLink = (paperId: string) =>
  publicJson<{ url: string; expires_in: number }>(
    `/demo/papers/${id(paperId)}/file`
  )
export const getDemoComparison = (papers: string[] | null) =>
  publicJson<Comparison>(
    `/demo/compare${papers?.length ? `?${new URLSearchParams({ papers: papers.join(",") })}` : ""}`
  )
export const getDemoGraph = () => publicJson<ProjectGraph>("/demo/graph")
export const getDemoEntity = (entityId: string) =>
  publicJson<EntityDetail>(`/demo/entities/${id(entityId)}`)
export const getDemoFile = (format: "csv" | "md", papers: string | null) =>
  apiFetch(
    `/demo/compare.${format}${papers ? `?${new URLSearchParams({ papers })}` : ""}`,
    {},
    null
  )
