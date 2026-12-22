import { Suspense } from "react"
import type { Metadata } from "next"
import Link from "next/link"
import { SearchX, TextSearch } from "lucide-react"

import { PageContainer } from "@/components/layout/page-container"
import { PaperTitleLink } from "@/components/papers/paper-title-link"
import { AddToProject } from "@/components/search/add-to-project"
import { SearchForm } from "@/components/search/search-form"
import { EmptyState } from "@/components/states/empty-state"
import { LoadingState } from "@/components/states/loading-state"
import { RetryErrorState } from "@/components/states/retry-error-state"
import { Button } from "@/components/ui/button"
import { ApiError, redirectIfSignedOut } from "@/lib/api"
import {
  formatAuthors,
  PAPER_TYPES,
  type SearchQuery,
  type SearchResults,
  type Work,
} from "@/lib/paper-format"
import { searchPapers } from "@/lib/papers"
import { getProjects } from "@/lib/projects"

export const metadata: Metadata = { title: "Search papers" }

type Params = Record<string, string | string[] | undefined>

function one(value: string | string[] | undefined) {
  return (Array.isArray(value) ? value[0] : value)?.trim() || undefined
}

function year(value: string | undefined) {
  const n = Number(value)
  return Number.isInteger(n) && n >= 1000 && n <= 3000 ? n : undefined
}

type Query = SearchQuery & { project?: string }

function readQuery(params: Params): Query | null {
  const q = one(params.q)
  if (!q) return null
  const type = one(params.type)
  const page = Number(one(params.page) ?? 1)
  return {
    q,
    from: year(one(params.from)),
    to: year(one(params.to)),
    type: PAPER_TYPES.some((t) => t.value === type) ? type : undefined,
    page: Number.isInteger(page) && page >= 1 ? page : 1,
    // Set when the search was opened from a project's "Add papers" dialog.
    project: one(params.project),
  }
}

function pageLink(query: Query, page: number) {
  const params = new URLSearchParams({ q: query.q })
  if (query.project) params.set("project", query.project)
  if (query.from) params.set("from", String(query.from))
  if (query.to) params.set("to", String(query.to))
  if (query.type) params.set("type", query.type)
  if (page > 1) params.set("page", String(page))
  return `/search?${params}`
}

export default async function SearchPage({
  searchParams,
}: {
  searchParams: Promise<Params>
}) {
  const query = readQuery(await searchParams)

  return (
    <PageContainer title="Search papers">
      <SearchForm values={query ?? {}} project={query?.project} />
      {query ? (
        // The key makes a new search show the skeleton again, below the form.
        <Suspense
          key={pageLink(query, query.page)}
          fallback={<LoadingState label="Searching papers" rows={6} />}
        >
          <Results query={query} />
        </Suspense>
      ) : (
        <EmptyState
          icon={TextSearch}
          title="Find papers to review"
          description="Search OpenAlex, an open catalogue of scholarly papers, by title, abstract and full text. Then add the papers you want to a project."
        />
      )}
    </PageContainer>
  )
}

async function Results({ query }: { query: Query }) {
  let found: SearchResults
  let projects: { id: string; name: string }[]
  try {
    ;[found, projects] = await Promise.all([searchPapers(query), getProjects()])
  } catch (error) {
    redirectIfSignedOut(error)
    if (
      error instanceof ApiError &&
      [0, 422, 502, 503].includes(error.status)
    ) {
      return (
        <RetryErrorState
          title="The search didn't work"
          description={
            error.status === 0
              ? "The server can't be reached. Please try again in a minute."
              : error.message
          }
        />
      )
    }
    throw error // shown by error.tsx
  }

  if (found.results.length === 0) {
    return (
      <EmptyState
        icon={SearchX}
        title="No papers found"
        description="Try fewer or different words, a wider range of years, or any type."
      />
    )
  }

  // Only one of the user's own projects counts; any other id is ignored.
  const target = projects.find((p) => p.id === query.project)
  const first = (found.page - 1) * found.page_size + 1
  const last = first + found.results.length - 1
  return (
    <section aria-label="Search results" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
        <p className="text-muted-foreground">
          {found.count.toLocaleString("en-GB")} results · showing {first}–{last}
        </p>
        {target && (
          <Link
            href={`/projects/${target.id}/papers`}
            className="underline underline-offset-4"
          >
            Back to {target.name}
          </Link>
        )}
      </div>
      <ol className="flex flex-col divide-y">
        {found.results.map((work) => (
          <li key={work.openalex_id} className="py-4 first:pt-0">
            <Result work={work} projects={projects} target={target} />
          </li>
        ))}
      </ol>
      <nav
        aria-label="Pages"
        className="flex items-center justify-between gap-4 text-sm"
      >
        <div className="flex gap-2">
          {found.page > 1 && (
            <Button asChild variant="outline" size="sm">
              <Link href={pageLink(query, found.page - 1)}>Previous</Link>
            </Button>
          )}
          {found.page < found.last_page && (
            <Button asChild variant="outline" size="sm">
              <Link href={pageLink(query, found.page + 1)}>Next</Link>
            </Button>
          )}
        </div>
        <p className="text-muted-foreground">
          Data from{" "}
          <a
            href="https://openalex.org"
            target="_blank"
            rel="noreferrer"
            className="underline underline-offset-4"
          >
            OpenAlex
          </a>
          , CC0
        </p>
      </nav>
    </section>
  )
}

function Result({
  work,
  projects,
  target,
}: {
  work: Work
  projects: { id: string; name: string }[]
  target?: { id: string; name: string }
}) {
  const details = [formatAuthors(work.authors), work.year, work.venue].filter(
    Boolean
  )

  return (
    <article className="flex gap-4">
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <h2 className="text-base leading-snug font-semibold">
          <PaperTitleLink paper={work} />
        </h2>
        <p className="text-sm text-muted-foreground">
          {details.join(" · ")}
          {work.doi && (
            <>
              {" · "}
              <a
                href={`https://doi.org/${work.doi}`}
                target="_blank"
                rel="noreferrer"
                className="font-mono break-all underline-offset-4 hover:underline"
              >
                {work.doi}
              </a>
            </>
          )}
        </p>
        {work.abstract && (
          <p className="line-clamp-3 text-sm">{work.abstract}</p>
        )}
      </div>
      <div className="shrink-0">
        <AddToProject
          openalexId={work.openalex_id}
          title={work.title}
          projects={projects}
          target={target}
        />
      </div>
    </article>
  )
}
