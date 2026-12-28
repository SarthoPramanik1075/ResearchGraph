import type { Metadata } from "next"
import Link from "next/link"
import { ArrowLeft } from "lucide-react"

import { PaperViewer, type PdfSource } from "@/components/paper/paper-viewer"
import { NotFoundState } from "@/components/states/not-found-state"
import { ApiError } from "@/lib/api"
import { getDemoItems, getDemoPaper, getDemoPdfLink } from "@/lib/demo"
import { formatAuthors, type Item, type Paper } from "@/lib/paper-format"

type Props = {
  params: Promise<{ paperId: string }>
  searchParams: Promise<{ item?: string | string[] }>
}

export const metadata: Metadata = { title: "Paper" }

export default async function DemoPaperPage({ params, searchParams }: Props) {
  const { paperId } = await params
  const { item } = await searchParams
  let paper: Paper
  let items: Item[]
  try {
    ;[paper, items] = await Promise.all([
      getDemoPaper(paperId),
      getDemoItems(paperId),
    ])
  } catch (error) {
    if (
      error instanceof ApiError &&
      (error.status === 404 || error.status === 422)
    )
      return <NotFoundState />
    throw error
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <Link
          href="/demo/papers"
          className="inline-flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft aria-hidden className="size-4" /> Papers
        </Link>
        <h2 className="text-xl font-semibold">{paper.title}</h2>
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
        projectId="demo"
        paper={paper}
        items={items}
        pdf={await pdfSource(paper)}
        initialItemId={typeof item === "string" ? item : null}
      />
    </div>
  )
}

async function pdfSource(paper: Paper): Promise<PdfSource> {
  if (!paper.has_pdf) return { kind: "none" }
  if (paper.pdf_url)
    return { kind: "free", paperId: paper.id, url: paper.pdf_url, demo: true }
  try {
    return { kind: "stored", url: (await getDemoPdfLink(paper.id)).url }
  } catch (error) {
    return {
      kind: "error",
      message:
        error instanceof ApiError && error.status !== 0 && error.message
          ? error.message
          : "The PDF can't be loaded right now.",
    }
  }
}
