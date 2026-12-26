"use client"

import { useRef, useState, useTransition } from "react"
import { useRouter } from "next/navigation"
import { ExternalLink, FileText, FileUp } from "lucide-react"

import { Button } from "@/components/ui/button"
import type { Paper } from "@/lib/paper-format"
import { UploadError, uploadPdf } from "@/lib/upload"

/** "Open" for a paper with a PDF; otherwise "Add", which uploads one. */
export function PdfCell({ paper }: { paper: Paper }) {
  const input = useRef<HTMLInputElement>(null)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [, startTransition] = useTransition()
  const router = useRouter()

  if (paper.has_pdf && paper.pdf_url) {
    return (
      <div className="flex flex-col items-start">
        <Button asChild variant="link" size="sm" className="px-0">
          {/* A free copy online: we read it but don't keep it, so open the original. */}
          <a
            href={paper.pdf_url}
            target="_blank"
            rel="noreferrer"
            aria-label={`Open the free PDF of “${paper.title}” (opens its website)`}
          >
            <ExternalLink aria-hidden /> Open
          </a>
        </Button>
        <span className="text-xs text-muted-foreground">Free copy</span>
      </div>
    )
  }

  if (paper.has_pdf) {
    return (
      <Button asChild variant="link" size="sm" className="px-0">
        {/* Opens a private link that works for five minutes. */}
        <a
          href={`/papers/${paper.id}/pdf`}
          target="_blank"
          rel="noreferrer"
          aria-label={`Open the PDF of “${paper.title}”`}
        >
          <FileText aria-hidden /> Open
        </a>
      </Button>
    )
  }

  async function upload(file: File) {
    setError(null)
    setUploading(true)
    try {
      await uploadPdf(`/papers/${encodeURIComponent(paper.id)}/file`, file)
      startTransition(() => router.refresh())
    } catch (e) {
      setError(e instanceof UploadError ? e.message : "The upload didn't work.")
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="flex flex-col items-start gap-1">
      <input
        ref={input}
        type="file"
        accept=".pdf,application/pdf"
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0]
          event.target.value = ""
          if (file) void upload(file)
        }}
      />
      <Button
        variant="outline"
        size="sm"
        disabled={uploading}
        onClick={() => input.current?.click()}
        aria-label={`Add a PDF to “${paper.title}”`}
      >
        <FileUp aria-hidden /> {uploading ? "Uploading..." : "Add"}
      </Button>
      {error && (
        <p role="alert" className="max-w-40 text-xs text-error">
          {error}
        </p>
      )}
    </div>
  )
}
