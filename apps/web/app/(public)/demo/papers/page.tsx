import type { Metadata } from "next"
import Link from "next/link"
import { FileText } from "lucide-react"

import { EmptyState } from "@/components/states/empty-state"
import { Badge } from "@/components/ui/badge"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { getDemo } from "@/lib/demo"
import { formatAuthors } from "@/lib/paper-format"

export const metadata: Metadata = { title: "Papers" }

export default async function DemoPapersPage() {
  const { papers } = await getDemo()
  if (papers.length === 0)
    return (
      <EmptyState
        icon={FileText}
        title="No papers yet"
        description="The demo's papers are being added."
      />
    )
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Paper</TableHead>
          <TableHead className="w-20">Year</TableHead>
          <TableHead className="w-32 text-right">Fields</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {papers.map((paper) => (
          <TableRow key={paper.id}>
            <TableCell className="whitespace-normal">
              <Link
                href={`/demo/papers/${paper.id}`}
                className="font-medium underline-offset-4 hover:underline"
              >
                {paper.title}
              </Link>
              <p className="text-sm text-muted-foreground">
                {[formatAuthors(paper.authors), paper.venue]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            </TableCell>
            <TableCell>{paper.year ?? "—"}</TableCell>
            <TableCell className="text-right">
              {paper.item_count > 0 ? (
                <Badge variant="secondary">{paper.item_count} values</Badge>
              ) : (
                <span className="text-sm text-muted-foreground">
                  Not read yet
                </span>
              )}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
