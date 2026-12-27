import type { Metadata } from "next"
import Link from "next/link"
import { Table2 } from "lucide-react"

import { CompareView } from "@/components/compare/compare-view"
import { EmptyState } from "@/components/states/empty-state"
import { Button } from "@/components/ui/button"
import { ApiError, redirectIfSignedOut } from "@/lib/api"
import type { Comparison, Paper } from "@/lib/paper-format"
import { getComparison, getPapers } from "@/lib/papers"

export const metadata: Metadata = { title: "Compare" }

type Props = {
  params: Promise<{ projectId: string }>
  searchParams: Promise<{ papers?: string | string[] }>
}

export default async function ComparePage({ params, searchParams }: Props) {
  const { projectId } = await params
  const raw = (await searchParams).papers
  const chosen =
    typeof raw === "string" && raw.trim()
      ? raw.split(",").filter(Boolean)
      : null

  let papers: Paper[]
  let table: Comparison
  try {
    ;[papers, table] = await Promise.all([
      getPapers(projectId),
      getComparison(projectId, chosen),
    ])
  } catch (error) {
    redirectIfSignedOut(error)
    // A link with papers that were removed, or a broken address.
    if (
      error instanceof ApiError &&
      (error.status === 404 || error.status === 422) &&
      chosen
    )
      return (
        <EmptyState
          icon={Table2}
          title="This comparison can't be shown"
          description={`${error.message} Choose the papers again.`}
          action={
            <Button asChild>
              <Link href={`/projects/${projectId}/compare`}>Start over</Link>
            </Button>
          }
        />
      )
    throw error // shown by error.tsx, with a "Try again" button
  }

  if (table.papers.length === 0)
    return (
      <EmptyState
        icon={Table2}
        title="Nothing to compare yet"
        description="The table is built from the fields extracted from each paper. Add papers with a PDF, let them be read and extracted, or add fields yourself on a paper's page."
        action={
          <Button asChild>
            <Link href={`/projects/${projectId}/papers`}>Go to Papers</Link>
          </Button>
        }
      />
    )

  return <CompareView projectId={projectId} papers={papers} table={table} />
}
