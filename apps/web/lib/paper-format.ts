// Types and helpers that both server and browser code may use.
// Requests to the API are in papers.ts, which only the server may import.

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
  has_pdf: boolean
  /** The free copy online that was read, when no PDF was uploaded. */
  pdf_url: string | null
  status: PaperStatus
  /** Why it failed, or why there is nothing to read, in words for the user. */
  status_reason: string | null
  /** Known once the PDF has been read. */
  page_count: number | null
  section_count: number | null
  /** What happened with the AI step; the reason is in words for the user. */
  extraction: Extraction
  extraction_reason: string | null
  /** Extracted items shown (not removed). */
  item_count: number
}

/**
 * The AI step after reading. "private": not a public paper, so not sent to the
 * free AI service. "mismatch": the uploaded PDF may not be this paper.
 */
export type Extraction =
  "none" | "private" | "over_quota" | "mismatch" | "waiting" | "done" | "failed"

/** One extracted value with its evidence. */
export type Item = {
  id: string
  field: FieldName
  position: number
  value: string
  quote: string | null
  page: number | null
  section: string | null
  /** Decided by our code, never by the AI. */
  evidence: "verified" | "found_in_table" | "unverified"
  origin: "ai" | "user"
  /** The user changed an item the AI wrote. */
  edited: boolean
  updated_at: string
  /** Where to highlight the quote: [left, top, right, bottom] as fractions of the page. */
  boxes: [number, number, number, number][]
}

export const FIELDS = [
  { name: "research_problem", label: "Research problem" },
  { name: "method", label: "Method" },
  { name: "models", label: "Models" },
  { name: "datasets", label: "Datasets" },
  { name: "metrics", label: "Metrics" },
  { name: "findings", label: "Key findings" },
  { name: "limitations", label: "Limitations" },
  { name: "future_work", label: "Future work" },
] as const

export type FieldName = (typeof FIELDS)[number]["name"]

/** Where a paper is in the background reading. */
export type PaperStatus =
  "none" | "queued" | "fetching" | "reading" | "extracting" | "ready" | "failed"

/** The background worker: on or off, and how many of my papers wait for it. */
export type Processing = { worker_online: boolean; waiting: number }

/** Papers the worker still has to finish. */
export function isWaiting(paper: Pick<Paper, "status">) {
  return ["queued", "fetching", "reading", "extracting"].includes(paper.status)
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

/** "A. Name, B. Name, C. Name +4" */
export function formatAuthors(authors: string[], shown = 3) {
  if (authors.length === 0) return "Unknown authors"
  const names = authors.slice(0, shown).join(", ")
  return authors.length > shown ? `${names} +${authors.length - shown}` : names
}

export type Usage = {
  pdf_bytes_used: number
  pdf_bytes_allowed: number
  /** AI extractions this month, and the monthly limit. */
  papers_extracted: number
  papers_allowed: number
}

/** 12582912 -> "12.0 MB" */
export function formatMegabytes(bytes: number) {
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

/** Where a paper lives online: its DOI, else arXiv, else OpenAlex. Null if none is known. */
export function paperUrl(paper: {
  doi: string | null
  arxiv_id: string | null
  openalex_id: string | null
}) {
  if (paper.doi) return `https://doi.org/${paper.doi}`
  if (paper.arxiv_id) return `https://arxiv.org/abs/${paper.arxiv_id}`
  if (paper.openalex_id) return `https://openalex.org/${paper.openalex_id}`
  return null
}

/** One paper's row in the Compare tab. */
export type ComparedPaper = {
  id: string
  title: string
  year: number | null
  authors: string[]
  status: PaperStatus
  extraction: Extraction
  extraction_reason: string | null
  items: Pick<
    Item,
    "id" | "field" | "value" | "page" | "evidence" | "origin" | "edited"
  >[]
}

export type Comparison = { fields: FieldName[]; papers: ComparedPaper[] }

/** The node types of a project's graph. Methods are sentences, so they stay on papers. */
export const NODE_KINDS = [
  { kind: "paper", label: "Papers", one: "paper" },
  { kind: "model", label: "Models", one: "model" },
  { kind: "dataset", label: "Datasets", one: "dataset" },
  { kind: "metric", label: "Metrics", one: "metric" },
] as const

export type NodeKind = (typeof NODE_KINDS)[number]["kind"]
export type EntityKind = Exclude<NodeKind, "paper">

export type GraphNode = {
  id: string
  kind: NodeKind
  label: string
  /** Entities: how many papers use it. Papers: how many names they use. */
  degree: number
  year: number | null
}

export type GraphEdge = {
  paper_id: string
  entity_id: string
  /** The best evidence among the paper's items for this name. */
  evidence: Item["evidence"]
}

export type ProjectGraph = {
  nodes: GraphNode[]
  edges: GraphEdge[]
  papers_without_names: number
  pending_merges: number
}

export type EntityDetail = {
  id: string
  type: EntityKind
  name: string
  aliases: string[]
  papers: {
    id: string
    title: string
    year: number | null
    items: Pick<Item, "id" | "value" | "quote" | "page" | "evidence">[]
  }[]
}

export type MergeSuggestion = {
  type: EntityKind
  reason: "abbreviation" | "initials" | "variant"
  a: { id: string; name: string; papers: number }
  b: { id: string; name: string; papers: number }
}
