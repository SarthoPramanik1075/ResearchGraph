import type { Metadata } from "next"
import Link from "next/link"
import { FileText, Search } from "lucide-react"

import { EmptyState } from "@/components/states/empty-state"
import { Button } from "@/components/ui/button"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { redirectIfSignedOut } from "@/lib/api"
import { formatAuthors, getPapers, type Paper } from "@/lib/papers"

export const metadata: Metadata = { title: "Papers" }

export default async function PapersPage({
  params,
}: {
  params: Promise<{ projectId: string }>
}) {
  const { projectId } = await params
  let papers: Paper[]
  try {
    papers = await getPapers(projectId)
  } catch (error) {
    redirectIfSignedOut(error)
    throw error // shown by error.tsx, with a "Try again" button
  }

  const searchButton = (
    <Button asChild>
      <Link href="/search">
        <Search aria-hidden /> Search papers
      </Link>
    </Button>
  )

  if (papers.length === 0) {
    return (
      <EmptyState
        icon={FileText}
        title="No papers yet"
        description="Search OpenAlex and add papers to this project. Adding by DOI, arXiv ID, BibTeX or PDF comes next."
        action={searchButton}
      />
    )
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between gap-4">
        <p className="text-sm text-muted-foreground">
          {papers.length === 1 ? "1 paper" : `${papers.length} papers`}
        </p>
        {searchButton}
      </div>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Title</TableHead>
            <TableHead>Authors</TableHead>
            <TableHead className="text-right">Year</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {papers.map((paper) => (
            <TableRow key={paper.id}>
              <TableCell className="max-w-xl whitespace-normal">
                <p className="font-medium">{paper.title}</p>
                {paper.venue && (
                  <p className="text-sm text-muted-foreground">{paper.venue}</p>
                )}
              </TableCell>
              <TableCell className="whitespace-normal text-muted-foreground">
                {formatAuthors(paper.authors, 2)}
              </TableCell>
              <TableCell className="text-right">{paper.year ?? "–"}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}
