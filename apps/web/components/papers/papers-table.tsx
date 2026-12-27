"use client"

import { useState } from "react"
import { SearchX, X } from "lucide-react"

import { PaperMenu } from "@/components/papers/paper-menu"
import { PaperStatus } from "@/components/papers/paper-status"
import { PaperTitleLink } from "@/components/papers/paper-title-link"
import { PdfCell } from "@/components/papers/pdf-cell"
import { EmptyState } from "@/components/states/empty-state"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { formatAuthors, isWaiting, type Paper } from "@/lib/paper-format"

function matches(paper: Paper, filter: string) {
  const words = filter.toLocaleLowerCase().split(/\s+/).filter(Boolean)
  const text = [paper.title, ...paper.tags].join(" ").toLocaleLowerCase()
  return words.every((word) => text.includes(word))
}

export function PapersTable({
  projectId,
  papers,
  actions,
}: {
  projectId: string
  papers: Paper[]
  /** Buttons shown at the right of the filter, such as "Add papers". */
  actions: React.ReactNode
}) {
  const [filter, setFilter] = useState("")
  const shown = papers.filter((paper) => matches(paper, filter))
  const waiting = papers.filter(isWaiting).length

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="relative w-full max-w-xs">
          <Input
            type="search"
            value={filter}
            onChange={(event) => setFilter(event.target.value)}
            aria-label="Filter by title or tag"
            placeholder="Filter by title or tag"
          />
        </div>
        <div className="flex items-center gap-2">{actions}</div>
      </div>

      <p aria-live="polite" className="text-sm text-muted-foreground">
        {filter
          ? `${shown.length} of ${papers.length} papers`
          : papers.length === 1
            ? "1 paper"
            : `${papers.length} papers`}
        {/* Also tells screen readers when reading finishes. */}
        {waiting > 0 && ` · ${waiting} waiting to be read`}
      </p>

      {shown.length === 0 ? (
        <EmptyState
          icon={SearchX}
          title="No papers match"
          description="Try other words, or clear the filter to see every paper."
          action={
            <Button variant="outline" onClick={() => setFilter("")}>
              <X aria-hidden /> Clear filter
            </Button>
          }
        />
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Title</TableHead>
              <TableHead>Authors</TableHead>
              <TableHead className="text-right">Year</TableHead>
              <TableHead>Tags</TableHead>
              <TableHead>PDF</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>
                <span className="sr-only">Actions</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {shown.map((paper) => (
              <TableRow key={paper.id}>
                <TableCell className="max-w-xl align-top whitespace-normal">
                  <p className="font-medium">
                    <PaperTitleLink
                      paper={paper}
                      href={`/projects/${projectId}/papers/${paper.id}`}
                    />
                  </p>
                  <p className="text-sm text-muted-foreground">
                    {paper.venue}
                    {paper.venue && (paper.doi ?? paper.arxiv_id) && " · "}
                    <span className="font-mono break-all">
                      {paper.doi ?? paper.arxiv_id}
                    </span>
                  </p>
                </TableCell>
                <TableCell className="align-top whitespace-normal text-muted-foreground">
                  {formatAuthors(paper.authors, 2)}
                </TableCell>
                <TableCell className="text-right align-top">
                  {paper.year ?? "–"}
                </TableCell>
                <TableCell className="align-top whitespace-normal">
                  <div className="flex flex-wrap gap-1">
                    {paper.tags.map((tag) => (
                      <Badge key={tag} variant="secondary" asChild>
                        <button
                          type="button"
                          onClick={() => setFilter(tag)}
                          aria-label={`Show papers tagged ${tag}`}
                        >
                          {tag}
                        </button>
                      </Badge>
                    ))}
                  </div>
                </TableCell>
                <TableCell className="align-top">
                  <PdfCell paper={paper} />
                </TableCell>
                <TableCell className="align-top">
                  <PaperStatus projectId={projectId} paper={paper} />
                </TableCell>
                <TableCell className="w-0 align-top">
                  <PaperMenu projectId={projectId} paper={paper} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  )
}
