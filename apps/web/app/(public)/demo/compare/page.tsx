import type { Metadata } from "next"
import Link from "next/link"
import { Table2 } from "lucide-react"

import { CompareView } from "@/components/compare/compare-view"
import { EmptyState } from "@/components/states/empty-state"
import { Button } from "@/components/ui/button"
import { ApiError } from "@/lib/api"
import { getDemo, getDemoComparison, type Demo } from "@/lib/demo"
import type { Comparison } from "@/lib/paper-format"

export const metadata: Metadata = { title: "Compare" }

type Props = { searchParams: Promise<{ papers?: string | string[] }> }

export default async function DemoComparePage({ searchParams }: Props) {
  const raw = (await searchParams).papers
  const chosen =
    typeof raw === "string" && raw.trim()
      ? raw.split(",").filter(Boolean)
      : null
  let demo: Demo
  let table: Comparison
  try {
    ;[demo, table] = await Promise.all([getDemo(), getDemoComparison(chosen)])
  } catch (error) {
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
              <Link href="/demo/compare">Start over</Link>
            </Button>
          }
        />
      )
    throw error
  }

  if (table.papers.length === 0)
    return (
      <EmptyState
        icon={Table2}
        title="Nothing to compare yet"
        description="The demo's papers haven't been read yet."
      />
    )
  return (
    <CompareView
      projectId={demo.project.id}
      papers={demo.papers}
      table={table}
    />
  )
}
