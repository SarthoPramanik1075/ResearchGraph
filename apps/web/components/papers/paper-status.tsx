"use client"

import { useState, useTransition } from "react"
import { CheckCircle2, Clock, Loader2, RotateCw, XCircle } from "lucide-react"

import { processPaper } from "@/app/(app)/projects/[projectId]/papers/actions"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import type { Paper } from "@/lib/paper-format"

/** The Status cell: where the paper is in the background reading. */
export function PaperStatus({
  projectId,
  paper,
}: {
  projectId: string
  paper: Paper
}) {
  switch (paper.status) {
    case "queued":
      return (
        <Cell>
          <Badge variant="outline">
            <Clock aria-hidden /> Queued
          </Badge>
          {/* A try failed and another follows: say why, so a stuck paper isn't a mystery. */}
          {paper.status_reason && (
            <Note>Last try: {paper.status_reason} Trying again soon.</Note>
          )}
        </Cell>
      )
    case "fetching":
    case "reading":
    case "extracting":
      return (
        <Cell>
          <Badge variant="outline">
            <Loader2 aria-hidden className="motion-safe:animate-spin" />
            {paper.status === "fetching"
              ? "Finding PDF…"
              : paper.status === "extracting"
                ? "Extracting…"
                : "Reading…"}
          </Badge>
        </Cell>
      )
    case "ready":
      return (
        <Cell>
          <Badge variant="outline" className="border-success/40 text-success">
            <CheckCircle2 aria-hidden /> Ready
          </Badge>
          <ReadyDetails paper={paper} />
        </Cell>
      )
    case "failed":
      return (
        <Cell>
          <Badge variant="destructive">
            <XCircle aria-hidden /> Failed
          </Badge>
          {paper.status_reason && <Note>{paper.status_reason}</Note>}
          <ProcessButton projectId={projectId} paper={paper} label="Retry" />
        </Cell>
      )
    default:
      // "none": nothing to read yet, or a PDF added before reading existed.
      return paper.has_pdf ? (
        <Cell>
          <Note>Not read yet.</Note>
          <ProcessButton projectId={projectId} paper={paper} label="Read" />
        </Cell>
      ) : (
        <Cell>
          <Note>{paper.status_reason ?? "No PDF yet."}</Note>
        </Cell>
      )
  }
}

function ReadyDetails({ paper }: { paper: Paper }) {
  const pages =
    paper.page_count === null
      ? null
      : paper.page_count === 1
        ? "1 page"
        : `${paper.page_count} pages`
  const sections = paper.section_count ?? 0
  return (
    <p className="text-xs text-muted-foreground">
      {pages}
      {pages && " · "}
      {sections === 0 ? (
        // Muted further, so it doesn't look as complete as a paper with sections.
        <span className="opacity-70">no sections</span>
      ) : sections === 1 ? (
        "1 section"
      ) : (
        `${sections} sections`
      )}
      {extractionNote(paper) && <> · {extractionNote(paper)}</>}
    </p>
  )
}

/** One short line on the AI step; the full reason is on the paper's page. */
function extractionNote(paper: Paper) {
  switch (paper.extraction) {
    case "done":
      return paper.item_count === 1 ? "1 item" : `${paper.item_count} items`
    case "private":
      return "not sent to the AI"
    case "over_quota":
      return "monthly AI limit reached"
    case "mismatch":
      return "PDF may not be this paper"
    case "waiting":
      return "waiting for the AI"
    case "failed":
      return "extraction failed"
    default:
      return null
  }
}

export function ProcessButton({
  projectId,
  paper,
  label,
}: {
  projectId: string
  paper: Paper
  label: string
}) {
  const [pending, startTransition] = useTransition()
  const [error, setError] = useState<string | null>(null)

  return (
    <>
      <Button
        variant="outline"
        size="sm"
        disabled={pending}
        aria-label={`${label} “${paper.title}”`}
        onClick={() =>
          startTransition(async () => {
            setError(null)
            const result = await processPaper(projectId, paper.id)
            if (result.error) setError(result.error)
          })
        }
      >
        <RotateCw
          aria-hidden
          className={pending ? "motion-safe:animate-spin" : ""}
        />
        {label}
      </Button>
      {error && (
        <p role="alert" className="text-xs text-error">
          {error}
        </p>
      )}
    </>
  )
}

function Cell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex max-w-56 flex-col items-start gap-1">{children}</div>
  )
}

function Note({ children }: { children: React.ReactNode }) {
  return (
    <p className="text-xs whitespace-normal text-muted-foreground">
      {children}
    </p>
  )
}
