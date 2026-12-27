import { apiJson } from "@/lib/api"
import type {
  Comparison,
  Item,
  Paper,
  SearchQuery,
  SearchResults,
} from "@/lib/paper-format"

export function searchPapers(query: SearchQuery) {
  const params = new URLSearchParams({ q: query.q, page: String(query.page) })
  if (query.from) params.set("year_from", String(query.from))
  if (query.to) params.set("year_to", String(query.to))
  if (query.type) params.set("type", query.type)
  return apiJson<SearchResults>(`/search?${params}`)
}

export function getPapers(projectId: string) {
  return apiJson<Paper[]>(`/projects/${encodeURIComponent(projectId)}/papers`)
}

export function getPaper(paperId: string) {
  return apiJson<Paper>(`/papers/${encodeURIComponent(paperId)}`)
}

export function getItems(paperId: string) {
  return apiJson<Item[]>(`/papers/${encodeURIComponent(paperId)}/items`)
}

/** A link to the uploaded PDF, valid for a few minutes. */
export function getPdfLink(paperId: string) {
  return apiJson<{ url: string; expires_in: number }>(
    `/papers/${encodeURIComponent(paperId)}/file`
  )
}

/** The chosen papers side by side; without a choice, the papers that have items. */
export function getComparison(projectId: string, papers: string[] | null) {
  const query = papers?.length
    ? `?${new URLSearchParams({ papers: papers.join(",") })}`
    : ""
  return apiJson<Comparison>(
    `/projects/${encodeURIComponent(projectId)}/compare${query}`
  )
}
