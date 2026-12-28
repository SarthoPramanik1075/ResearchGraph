"use client"

import { useState } from "react"
import dynamic from "next/dynamic"

import { FieldsPanel } from "@/components/paper/fields-panel"
import { Skeleton } from "@/components/ui/skeleton"
import type { Item, Paper } from "@/lib/paper-format"

/** Where the PDF comes from (decided on the server). */
export type PdfSource =
  | { kind: "none" }
  | { kind: "stored"; url: string }
  /** demo: the public demo's copy, fetched without signing in. */
  | { kind: "free"; paperId: string; url: string; demo?: boolean }
  | { kind: "error"; message: string }

// pdf.js only runs in the browser.
const PdfPane = dynamic(() => import("@/components/paper/pdf-pane"), {
  ssr: false,
  loading: () => (
    <Skeleton className="h-full min-h-[32rem] w-full motion-reduce:animate-none" />
  ),
})

/** The split view: the PDF on the left, the extracted fields on the right.
 * "source" on a field turns the PDF to its page and highlights the quote. */
export function PaperViewer({
  projectId,
  paper,
  items,
  pdf,
  initialItemId = null,
}: {
  projectId: string
  paper: Paper
  items: Item[]
  pdf: PdfSource
  initialItemId?: string | null
}) {
  // Opened from a link to one item: start on its page, with its quote shown.
  const initial = items.find((i) => i.id === initialItemId && i.page !== null)
  const [page, setPage] = useState(initial?.page ?? 1)
  const [active, setActive] = useState<Item | null>(initial ?? null)

  function showSource(item: Item) {
    if (item.page === null) return
    setPage(item.page)
    setActive(item)
  }

  return (
    // At tablet width the panes stack, fields first.
    <div className="grid gap-4 lg:h-[calc(100dvh-15rem)] lg:min-h-[32rem] lg:grid-cols-[11fr_9fr]">
      <section
        aria-label="PDF"
        className="order-2 flex min-h-[32rem] flex-col overflow-hidden rounded-lg border lg:order-1 lg:min-h-0"
      >
        <PdfPane
          source={pdf}
          page={page}
          onPageChange={(next) => {
            setPage(next)
            if (active?.page !== next) setActive(null)
          }}
          highlight={active?.page === page ? active.boxes : []}
          highlightKey={active?.id ?? null}
        />
      </section>
      <section
        aria-label="Extracted fields"
        className="order-1 flex flex-col overflow-hidden rounded-lg border lg:order-2"
      >
        <FieldsPanel
          projectId={projectId}
          paper={paper}
          items={items}
          activeId={active?.id ?? null}
          onSource={showSource}
        />
      </section>
    </div>
  )
}
