"use client"

import { useState, useTransition } from "react"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import {
  AlertTriangle,
  BadgeCheck,
  ChevronDown,
  Download,
  ListChecks,
  Table2,
} from "lucide-react"

import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import {
  FIELDS,
  type ComparedPaper,
  type Comparison,
  type Paper,
} from "@/lib/paper-format"
import { cn } from "@/lib/utils"

const MAX_PAPERS = 30

export function CompareView({
  projectId,
  papers,
  table,
}: {
  projectId: string
  /** All the project's papers, for the chooser. */
  papers: Paper[]
  table: Comparison
}) {
  const router = useRouter()
  const pathname = usePathname()
  const [pending, startTransition] = useTransition()
  const [foundOnly, setFoundOnly] = useState(false)
  const chosen = table.papers.map((p) => p.id)
  const columns = FIELDS.filter((f) => table.fields.includes(f.name))

  function choose(next: string[]) {
    const query =
      next.length > 0
        ? `?${new URLSearchParams({ papers: next.join(",") })}`
        : ""
    startTransition(() =>
      router.replace(`${pathname}${query}`, { scroll: false })
    )
  }

  const exportQuery = new URLSearchParams({ papers: chosen.join(",") })

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="outline" disabled={pending}>
              <ListChecks aria-hidden /> Choose papers ({chosen.length} of{" "}
              {papers.length})
              <ChevronDown aria-hidden />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent
            align="start"
            className="max-h-96 w-96 overflow-auto"
          >
            <DropdownMenuLabel>Papers in the table</DropdownMenuLabel>
            {papers.map((paper) => {
              const checked = chosen.includes(paper.id)
              const empty = paper.item_count === 0
              return (
                <DropdownMenuCheckboxItem
                  key={paper.id}
                  checked={checked}
                  // Keep the menu open to choose several.
                  onSelect={(event) => event.preventDefault()}
                  // The last one stays: an empty choice would mean "all".
                  disabled={
                    checked ? chosen.length === 1 : chosen.length >= MAX_PAPERS
                  }
                  onCheckedChange={(on) =>
                    choose(
                      on
                        ? [...chosen, paper.id]
                        : chosen.filter((id) => id !== paper.id)
                    )
                  }
                >
                  <span className="flex flex-col">
                    <span className={cn(empty && "text-muted-foreground")}>
                      {paper.title}
                    </span>
                    {empty && (
                      <span className="text-xs text-muted-foreground">
                        No fields yet
                      </span>
                    )}
                  </span>
                </DropdownMenuCheckboxItem>
              )
            })}
          </DropdownMenuContent>
        </DropdownMenu>
        <Button
          variant={foundOnly ? "secondary" : "ghost"}
          aria-pressed={foundOnly}
          onClick={() => setFoundOnly(!foundOnly)}
        >
          Found in the PDF only
        </Button>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="outline" className="ml-auto">
              <Download aria-hidden /> Export
              <ChevronDown aria-hidden />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            {/* Plain links: the browser downloads the file the route sends. */}
            <DropdownMenuItem asChild>
              <a
                href={`/projects/${projectId}/compare/export?format=csv&${exportQuery}`}
                download
              >
                CSV (spreadsheet)
              </a>
            </DropdownMenuItem>
            <DropdownMenuItem asChild>
              <a
                href={`/projects/${projectId}/compare/export?format=md&${exportQuery}`}
                download
              >
                Markdown
              </a>
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <p className="max-w-60 px-2 py-1.5 text-xs text-muted-foreground">
              Exports show every value with its page, and mark unverified ones.
            </p>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>

      <div
        className={cn(
          "overflow-x-auto rounded-lg border transition-opacity",
          pending && "opacity-60"
        )}
      >
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="sticky left-0 z-10 min-w-52 bg-background">
                Paper
              </TableHead>
              {columns.map((field) => (
                <TableHead key={field.name} className="min-w-48">
                  {field.label}
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {table.papers.map((paper) => (
              <PaperRow
                key={paper.id}
                projectId={projectId}
                paper={paper}
                columns={columns.map((c) => c.name)}
                foundOnly={foundOnly}
              />
            ))}
          </TableBody>
        </Table>
      </div>
      <p className="text-xs text-muted-foreground">
        Names are shown as each paper writes them. Click a value to see its
        quote in the paper.
      </p>
    </div>
  )
}

function PaperRow({
  projectId,
  paper,
  columns,
  foundOnly,
}: {
  projectId: string
  paper: ComparedPaper
  columns: string[]
  foundOnly: boolean
}) {
  const paperHref = `/projects/${projectId}/papers/${paper.id}`
  const items = foundOnly
    ? paper.items.filter((i) => i.evidence !== "unverified")
    : paper.items
  const title = (
    <TableCell className="sticky left-0 z-10 max-w-64 bg-background align-top whitespace-normal">
      <Link
        href={paperHref}
        className="font-medium underline-offset-4 hover:underline"
      >
        {paper.title}
      </Link>
      {paper.year && (
        <span className="text-sm text-muted-foreground"> ({paper.year})</span>
      )}
    </TableCell>
  )

  // No items, and the AI step didn't run: say why across the row.
  if (paper.items.length === 0 && paper.extraction !== "done")
    return (
      <TableRow>
        {title}
        <TableCell
          colSpan={columns.length}
          className="align-top text-sm whitespace-normal text-muted-foreground"
        >
          <Table2
            aria-hidden
            className="mr-1 inline size-4 align-text-bottom"
          />
          {paper.extraction_reason ?? "Not extracted yet."}{" "}
          <Link
            href={paperHref}
            className="text-link underline-offset-4 hover:underline"
          >
            Open the paper
          </Link>{" "}
          to add fields yourself.
        </TableCell>
      </TableRow>
    )

  return (
    <TableRow>
      {title}
      {columns.map((field) => {
        const cell = items.filter((i) => i.field === field)
        return (
          <TableCell
            key={field}
            className="max-w-72 align-top whitespace-normal"
          >
            {cell.length === 0 ? (
              <span className="text-muted-foreground">—</span>
            ) : (
              <ul className="flex flex-col gap-1.5">
                {cell.map((item) => (
                  <li key={item.id}>
                    <Link
                      href={`${paperHref}?item=${item.id}`}
                      className={cn(
                        "underline-offset-4 hover:underline",
                        item.evidence === "unverified" &&
                          "text-muted-foreground"
                      )}
                    >
                      {item.value}
                    </Link>{" "}
                    <Evidence item={item} />
                  </li>
                ))}
              </ul>
            )}
          </TableCell>
        )
      })}
    </TableRow>
  )
}

function Evidence({ item }: { item: ComparedPaper["items"][number] }) {
  const page = item.page === null ? "no source" : `p.${item.page}`
  switch (item.evidence) {
    case "verified":
      return (
        <span className="inline-flex items-center gap-0.5 text-xs text-success">
          {page}
          <BadgeCheck aria-label="quote found" className="size-3" />
        </span>
      )
    case "found_in_table":
      return (
        <span
          className="text-xs text-muted-foreground"
          title="The name is printed on this page, usually in a table."
        >
          {page} · name on page
        </span>
      )
    default:
      return (
        <span
          className="inline-flex items-center gap-0.5 text-xs text-warning"
          title="The quote isn't in the PDF. Check this value yourself."
        >
          <AlertTriangle aria-hidden className="size-3" />
          {page} · unverified
        </span>
      )
  }
}
