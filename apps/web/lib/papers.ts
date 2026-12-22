import { apiJson } from "@/lib/api"

/** A paper as OpenAlex describes it, before it is added to a project. */
export type Work = {
  openalex_id: string
  doi: string | null
  arxiv_id: string | null
  title: string
  authors: string[]
  year: number | null
  venue: string | null
  type: string | null
  abstract: string | null
}

export type SearchResults = {
  count: number
  page: number
  page_size: number
  last_page: number
  results: Work[]
}

/** A paper in a project. */
export type Paper = Work & {
  id: string
  openalex_id: string | null
  tags: string[]
  source: "search" | "id" | "bibtex" | "pdf"
  created_at: string
}

/** The publication types the search can filter by, as OpenAlex names them. */
export const PAPER_TYPES = [
  { value: "article", label: "Journal article" },
  { value: "conference-paper", label: "Conference paper" },
  { value: "preprint", label: "Preprint" },
  { value: "review", label: "Review" },
  { value: "book-chapter", label: "Book chapter" },
  { value: "dissertation", label: "Dissertation" },
] as const

export type SearchQuery = {
  q: string
  from?: number
  to?: number
  type?: string
  page: number
}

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

/** "A. Name, B. Name, C. Name +4" */
export function formatAuthors(authors: string[], shown = 3) {
  if (authors.length === 0) return "Unknown authors"
  const names = authors.slice(0, shown).join(", ")
  return authors.length > shown ? `${names} +${authors.length - shown}` : names
}
