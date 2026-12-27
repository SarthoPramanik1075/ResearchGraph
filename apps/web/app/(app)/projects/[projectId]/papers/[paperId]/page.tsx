import type { Metadata } from "next"
import Link from "next/link"
import { ArrowLeft } from "lucide-react"

import { PaperViewer, type PdfSource } from "@/components/paper/paper-viewer"
import { LiveRefresh } from "@/components/papers/live-refresh"
import { PaperTitleLink } from "@/components/papers/paper-title-link"
import { NotFoundState } from "@/components/states/not-found-state"
import { ApiError, redirectIfSignedOut } from "@/lib/api"
import {
  formatAuthors,
  isWaiting,
  type Item,
  type Paper,
} from "@/lib/paper-format"
import { getItems, getPaper, getPdfLink } from "@/lib/papers"

type Props = {
  params: Promise<{ projectId: string; paperId: string }>
  /** ?item=<id>: open with that item's source shown (links from Compare). */
  searchParams: Promise<{ item?: string | string[] }>
}

export const metadata: Metadata = { title: "Paper" }

export default async function PaperPage({ params, searchParams }: Props) {
  const { projectId, paperId } = await params
  const { item } = await searchParams
  let paper: Paper
  let items: Item[]
  try {
    ;[paper, items] = await Promise.all([getPaper(paperId), getItems(paperId)])
  } catch (error) {
    redirectIfSignedOut(error)
    if (
      error instanceof ApiError &&
      (error.status === 404 || error.status === 422)
    )
      return <NotFoundState />
    throw error // shown by error.tsx, with a "Try again" button
  }

  return (
    <div className="flex flex-col gap-4">
      <LiveRefresh active={isWaiting(paper)} />
      <div className="flex flex-col gap-1">
        <Link
          href={`/projects/${projectId}/papers`}
          className="inline-flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft aria-hidden className="size-4" /> Papers
        </Link>
        <h2 className="text-xl font-semibold">
          <PaperTitleLink paper={paper} />
        </h2>
        <p className="text-sm text-muted-foreground">
          {[formatAuthors(paper.authors), paper.year, paper.venue]
            .filter(Boolean)
            .join(" · ")}
          {(paper.doi ?? paper.arxiv_id) && (
            <>
              {" · "}
              <span className="font-mono break-all">
                {paper.doi ?? paper.arxiv_id}
              </span>
            </>
          )}
        </p>
      </div>
      <PaperViewer
        projectId={projectId}
        paper={paper}
        items={items}
        pdf={await pdfSource(paper)}
        initialItemId={typeof item === "string" ? item : null}
      />
    </div>
  )
}

/** Where the viewer gets the PDF: a short-lived link to the uploaded file, or
 * the free copy, which our API fetches again because we don't store it. */
async function pdfSource(paper: Paper): Promise<PdfSource> {
  if (!paper.has_pdf) return { kind: "none" }
  if (paper.pdf_url)
    return { kind: "free", paperId: paper.id, url: paper.pdf_url }
  try {
    return { kind: "stored", url: (await getPdfLink(paper.id)).url }
  } catch (error) {
    redirectIfSignedOut(error)
    return {
      kind: "error",
      message:
        error instanceof ApiError && error.status !== 0 && error.message
          ? error.message
          : "The PDF can't be loaded right now.",
    }
  }
}
