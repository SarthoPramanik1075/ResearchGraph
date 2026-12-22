import { apiJson } from "@/lib/api"
import type { Paper, SearchQuery, SearchResults } from "@/lib/paper-format"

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
