"use client"

import { useCallback, useEffect, useMemo, useRef, useState } from "react"
import {
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  FileX,
  Minus,
  Plus,
  RotateCw,
} from "lucide-react"
import { Document, Page, pdfjs } from "react-pdf"

import type { PdfSource } from "@/components/paper/paper-viewer"
import { EmptyState } from "@/components/states/empty-state"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { createClient } from "@/lib/supabase/client"

// pdf.js reads PDFs in a separate thread (a web worker), bundled from its package.
pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url
).toString()

const ZOOMS = [0.5, 0.75, 1, 1.25, 1.5, 2]

type Fetched = { attempt: number; data?: Uint8Array; error?: string }

/** Shows one page of the PDF, with the active quote highlighted. */
export default function PdfPane({
  source,
  page,
  onPageChange,
  highlight,
  highlightKey,
}: {
  source: PdfSource
  page: number
  onPageChange: (page: number) => void
  highlight: [number, number, number, number][]
  highlightKey: string | null
}) {
  const [attempt, setAttempt] = useState(0)
  const [fetched, setFetched] = useState<Fetched | null>(null)
  const [openError, setOpenError] = useState<string | null>(null)
  const [pages, setPages] = useState(0)
  const [zoom, setZoom] = useState(2) // index into ZOOMS: 100%
  const [width, setWidth] = useState(0)
  const frame = useRef<HTMLDivElement>(null)
  const firstBox = useRef<HTMLDivElement>(null)
  // The first link is kept: the page refreshes while a paper is processed, and each
  // refresh brings a new link to the same file, which would load it again.
  const [storedUrl] = useState(source.kind === "stored" ? source.url : null)
  const freePaperId = source.kind === "free" ? source.paperId : null
  const demo = source.kind === "free" && source.demo === true

  // The free copy comes through our API, which needs the user's token.
  useEffect(() => {
    if (freePaperId === null) return
    let cancelled = false
    const finish = (result: Omit<Fetched, "attempt">) => {
      if (!cancelled) setFetched({ attempt, ...result })
    }
    ;(async () => {
      // The demo's copy is public; a user's own needs their token.
      let headers: HeadersInit = {}
      if (!demo) {
        const { data } = await createClient().auth.getSession()
        const token = data.session?.access_token
        if (!token)
          return finish({
            error: "Your session has ended. Please sign in again.",
          })
        headers = { Authorization: `Bearer ${token}` }
      }
      try {
        const response = await fetch(
          `${process.env.NEXT_PUBLIC_API_URL ?? ""}${demo ? "/demo" : ""}/papers/${encodeURIComponent(freePaperId)}/free-copy`,
          { headers }
        )
        if (!response.ok) {
          const body = await response.json().catch(() => null)
          return finish({
            error:
              typeof body?.detail === "string"
                ? body.detail
                : "The free copy can't be loaded right now.",
          })
        }
        finish({ data: new Uint8Array(await response.arrayBuffer()) })
      } catch {
        // No answer at all.
        finish({ error: "The server can't be reached. Please try again." })
      }
    })()
    return () => {
      cancelled = true
    }
  }, [freePaperId, attempt, demo])

  const current = fetched?.attempt === attempt ? fetched : null
  // pdf.js takes over the object it is given, so it gets one stable object per file.
  const freeData = current?.data
  const documentFile = useMemo(
    () =>
      storedUrl ? { url: storedUrl } : freeData ? { data: freeData } : null,
    [storedUrl, freeData]
  )
  const error = openError ?? current?.error ?? null

  // The page fills the pane's width at 100%.
  useEffect(() => {
    const element = frame.current
    if (!element) return
    const observer = new ResizeObserver(([entry]) =>
      setWidth(Math.floor(entry.contentRect.width) - 32)
    )
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  const scrollToHighlight = useCallback(() => {
    firstBox.current?.scrollIntoView({ block: "center", behavior: "smooth" })
  }, [])
  // A new item on the page already shown: no new render, so scroll now.
  useEffect(() => {
    if (highlightKey) scrollToHighlight()
  }, [highlightKey, scrollToHighlight])

  if (source.kind === "none")
    return (
      <Centered>
        <EmptyState
          icon={FileX}
          title="No PDF yet"
          description="Upload this paper's PDF in the Papers tab to read it here."
        />
      </Centered>
    )
  if (source.kind === "error" || error)
    return (
      <Centered>
        <EmptyState
          icon={FileX}
          title="The PDF can't be shown"
          description={source.kind === "error" ? source.message : error!}
          action={
            <div className="flex flex-wrap justify-center gap-2">
              {source.kind === "free" && (
                <>
                  <Button
                    variant="outline"
                    onClick={() => {
                      setOpenError(null)
                      setAttempt((n) => n + 1)
                    }}
                  >
                    <RotateCw aria-hidden /> Try again
                  </Button>
                  <Button asChild variant="outline">
                    <a href={source.url} target="_blank" rel="noreferrer">
                      <ExternalLink aria-hidden /> Open it on its site
                    </a>
                  </Button>
                </>
              )}
            </div>
          }
        />
      </Centered>
    )

  const loading = (
    <div className="flex flex-col items-center gap-2 p-4">
      <Skeleton className="h-[28rem] w-full max-w-xl motion-reduce:animate-none" />
      {source.kind === "free" && (
        <p className="text-sm text-muted-foreground">
          Fetching the free copy from its site…
        </p>
      )}
    </div>
  )

  return (
    <>
      <div className="flex items-center justify-between gap-2 border-b p-2 text-sm">
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="icon"
            aria-label="Previous page"
            disabled={page <= 1}
            onClick={() => onPageChange(page - 1)}
          >
            <ChevronLeft aria-hidden />
          </Button>
          <span aria-live="polite">
            Page {page} of {pages || "…"}
          </span>
          <Button
            variant="ghost"
            size="icon"
            aria-label="Next page"
            disabled={pages === 0 || page >= pages}
            onClick={() => onPageChange(page + 1)}
          >
            <ChevronRight aria-hidden />
          </Button>
        </div>
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="icon"
            aria-label="Zoom out"
            disabled={zoom === 0}
            onClick={() => setZoom(zoom - 1)}
          >
            <Minus aria-hidden />
          </Button>
          <span className="w-12 text-center">{ZOOMS[zoom] * 100}%</span>
          <Button
            variant="ghost"
            size="icon"
            aria-label="Zoom in"
            disabled={zoom === ZOOMS.length - 1}
            onClick={() => setZoom(zoom + 1)}
          >
            <Plus aria-hidden />
          </Button>
        </div>
      </div>
      <div ref={frame} className="flex-1 overflow-auto bg-muted/40 p-4">
        {documentFile === null ? (
          loading
        ) : (
          <Document
            file={documentFile}
            loading={loading}
            onLoadSuccess={({ numPages }) => setPages(numPages)}
            onLoadError={() =>
              setOpenError("This PDF can't be opened in the browser.")
            }
          >
            {width > 0 && (
              <div className="relative mx-auto w-fit shadow-sm">
                <Page
                  pageNumber={Math.min(page, pages || page)}
                  width={width * ZOOMS[zoom]}
                  renderTextLayer={false}
                  renderAnnotationLayer={false}
                  loading={loading}
                  onRenderSuccess={scrollToHighlight}
                />
                {/* The quote's lines, as fractions of the page: right at any zoom. */}
                {highlight.map(([left, top, right, bottom], index) => (
                  <div
                    key={`${highlightKey}-${index}`}
                    ref={index === 0 ? firstBox : undefined}
                    aria-hidden
                    className="pointer-events-none absolute rounded-sm bg-yellow-300/45 mix-blend-multiply"
                    style={{
                      left: `${left * 100}%`,
                      top: `${top * 100}%`,
                      width: `${(right - left) * 100}%`,
                      height: `${(bottom - top) * 100}%`,
                    }}
                  />
                ))}
              </div>
            )}
          </Document>
        )}
      </div>
    </>
  )
}

function Centered({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex flex-1 items-center justify-center p-4">
      {children}
    </div>
  )
}
