"use client"

import { useActionState, useState } from "react"
import Form from "next/form"
import { useRouter } from "next/navigation"
import { Plus, Search } from "lucide-react"

import {
  addByIds,
  importBibtex,
  type AddByIdsState,
  type ImportState,
} from "@/app/(app)/projects/[projectId]/papers/actions"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { formatMegabytes, type Paper, type Usage } from "@/lib/paper-format"
import { UploadError, uploadPdf } from "@/lib/upload"

const EMPTY: AddByIdsState = { error: null, results: [] }
const NO_IMPORT: ImportState = { error: null, summary: null }

export function AddPapersDialog({
  projectId,
  usage,
}: {
  projectId: string
  /** How much of the PDF allowance is used; null if it couldn't be loaded. */
  usage: Usage | null
}) {
  const [open, setOpen] = useState(false)
  // A new key clears the DOI / arXiv form each time the dialog opens.
  const [formKey, setFormKey] = useState(0)

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next)
        if (next) setFormKey((k) => k + 1)
      }}
    >
      <DialogTrigger asChild>
        <Button>
          <Plus aria-hidden /> Add papers
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Add papers</DialogTitle>
          <DialogDescription>
            Find papers in OpenAlex, paste their DOIs or arXiv IDs, import a
            BibTeX file, or upload PDFs.
          </DialogDescription>
          {usage && (
            <p className="text-sm text-muted-foreground">
              AI extraction this month: {usage.papers_extracted} of{" "}
              {usage.papers_allowed} papers. Only public papers (arXiv or open
              access) are sent to the AI.
            </p>
          )}
        </DialogHeader>
        <Tabs defaultValue="search">
          <TabsList>
            <TabsTrigger value="search">Search</TabsTrigger>
            <TabsTrigger value="ids">DOI / arXiv</TabsTrigger>
            <TabsTrigger value="bibtex">BibTeX</TabsTrigger>
            <TabsTrigger value="pdf">PDF</TabsTrigger>
          </TabsList>
          <TabsContent value="search" className="pt-2">
            {/* Opens the search page; its "Add" button then adds to this project. */}
            <Form action="/search" className="flex gap-2">
              <input type="hidden" name="project" value={projectId} />
              <Input
                name="q"
                type="search"
                required
                maxLength={300}
                aria-label="Words to search for"
                placeholder="For example: vision transformer"
              />
              <Button type="submit">
                <Search aria-hidden /> Search
              </Button>
            </Form>
          </TabsContent>
          <TabsContent value="ids" className="pt-2">
            <IdsForm key={formKey} projectId={projectId} />
          </TabsContent>
          <TabsContent value="bibtex" className="pt-2">
            <BibtexForm key={formKey} projectId={projectId} />
          </TabsContent>
          <TabsContent value="pdf" className="pt-2">
            <PdfForm key={formKey} projectId={projectId} usage={usage} />
          </TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  )
}

function IdsForm({ projectId }: { projectId: string }) {
  const [state, action, pending] = useActionState(
    addByIds.bind(null, projectId),
    EMPTY
  )
  const added = state.results.filter((r) => r.status === "added").length
  const duplicates = state.results.filter((r) => r.status === "duplicate")
  const failed = state.results.filter((r) => r.status === "error")

  return (
    <form action={action} className="flex flex-col gap-3">
      <div className="flex flex-col gap-2">
        <Label htmlFor="ids">DOIs or arXiv IDs, one per line</Label>
        <Textarea
          id="ids"
          name="ids"
          rows={4}
          required
          className="font-mono"
          placeholder={"1512.03385\n10.1109/CVPR.2016.90"}
        />
      </div>
      {state.error && (
        <p role="alert" className="text-sm text-error">
          {state.error}
        </p>
      )}
      {state.results.length > 0 && (
        <div aria-live="polite" className="flex flex-col gap-1 text-sm">
          <p>
            {added} added
            {duplicates.length > 0 && `, ${duplicates.length} already here`}
            {failed.length > 0 && `, ${failed.length} not added`}
          </p>
          {failed.length > 0 && (
            <ul className="flex flex-col gap-1 text-error">
              {failed.map((r) => (
                <li key={r.id}>
                  <span className="font-mono">{r.id}</span>: {r.message}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
      <Button type="submit" disabled={pending} className="self-end">
        {pending ? "Adding..." : "Add"}
      </Button>
    </form>
  )
}

function BibtexForm({ projectId }: { projectId: string }) {
  const [state, action, pending] = useActionState(
    importBibtex.bind(null, projectId),
    NO_IMPORT
  )
  const summary = state.summary

  return (
    <form action={action} className="flex flex-col gap-3">
      <div className="flex flex-col gap-2">
        <Label htmlFor="bibtex-file">BibTeX file (.bib), up to 1 MB</Label>
        <Input
          id="bibtex-file"
          name="file"
          type="file"
          required
          accept=".bib,.bibtex,.txt,text/x-bibtex,application/x-bibtex"
        />
        <p className="text-sm text-muted-foreground">
          From Zotero, Mendeley, Google Scholar or any reference manager.
          OpenAlex fills in details the file leaves out.
        </p>
      </div>
      {state.error && (
        <p role="alert" className="text-sm text-error">
          {state.error}
        </p>
      )}
      {summary && (
        <div aria-live="polite" className="flex flex-col gap-1 text-sm">
          <p>
            {summary.added} added
            {summary.already_here > 0 &&
              `, ${summary.already_here} already here`}
            {summary.problems.length > 0 &&
              `, ${summary.problems.length} could not be read`}
          </p>
          {summary.note && (
            <p className="text-muted-foreground">{summary.note}</p>
          )}
          {summary.problems.length > 0 && (
            <ul className="flex max-h-40 flex-col gap-1 overflow-y-auto text-error">
              {summary.problems.map((problem, i) => (
                <li key={i}>
                  <span className="font-mono">{problem.entry}</span>:{" "}
                  {problem.reason}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
      <Button type="submit" disabled={pending} className="self-end">
        {pending ? "Importing..." : "Import"}
      </Button>
    </form>
  )
}

const MAX_FILES = 10

type PdfResult = { name: string; message: string; ok: boolean }

type PdfAdded = { result: "added" | "attached"; matched: boolean; paper: Paper }

function describe(added: PdfAdded) {
  if (added.result === "attached")
    return `Attached to “${added.paper.title}”, already in this project.`
  if (added.matched) return `Added “${added.paper.title}”, matched in OpenAlex.`
  return `Added as “${added.paper.title}”: no matching paper was found in OpenAlex, so the title comes from the file.`
}

function PdfForm({
  projectId,
  usage,
}: {
  projectId: string
  usage: Usage | null
}) {
  const [results, setResults] = useState<PdfResult[]>([])
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const router = useRouter()

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const files = Array.from(
      (new FormData(event.currentTarget).getAll("files") as File[]).filter(
        (f) => f.size > 0
      )
    )
    setError(null)
    setResults([])
    if (files.length === 0) return setError("Choose at least one PDF.")
    if (files.length > MAX_FILES)
      return setError(`Choose at most ${MAX_FILES} PDFs at a time.`)
    const done: PdfResult[] = []
    // One after another, so the results come in order and the server isn't flooded.
    for (const file of files) {
      setBusy(file.name)
      try {
        const added = await uploadPdf<PdfAdded>(
          `/projects/${encodeURIComponent(projectId)}/papers/pdf`,
          file
        )
        done.push({ name: file.name, message: describe(added), ok: true })
      } catch (e) {
        const message =
          e instanceof UploadError ? e.message : "The upload didn't work."
        done.push({ name: file.name, message, ok: false })
      }
      setResults([...done])
    }
    setBusy(null)
    if (done.some((r) => r.ok)) router.refresh()
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <div className="flex flex-col gap-2">
        <Label htmlFor="pdf-files">PDFs, up to 20 MB each</Label>
        <Input
          id="pdf-files"
          name="files"
          type="file"
          multiple
          required
          accept=".pdf,application/pdf"
        />
        <p className="text-sm text-muted-foreground">
          {usage
            ? `${formatMegabytes(usage.pdf_bytes_used)} of ${formatMegabytes(usage.pdf_bytes_allowed)} used, across all your projects.`
            : "You can store 50 MB of PDFs across all your projects."}{" "}
          The paper is matched in OpenAlex when the PDF shows its arXiv ID or
          DOI and its title.
        </p>
      </div>
      {error && (
        <p role="alert" className="text-sm text-error">
          {error}
        </p>
      )}
      {results.length > 0 && (
        <ul
          aria-live="polite"
          className="flex max-h-48 flex-col gap-1 overflow-y-auto text-sm"
        >
          {results.map((r, i) => (
            <li key={i} className={r.ok ? undefined : "text-error"}>
              <span className="font-mono break-all">{r.name}</span>: {r.message}
            </li>
          ))}
        </ul>
      )}
      <Button type="submit" disabled={busy !== null} className="self-end">
        {busy ? "Uploading..." : "Upload"}
      </Button>
      {busy && (
        <p className="text-sm text-muted-foreground" aria-live="polite">
          Uploading {busy}…
        </p>
      )}
    </form>
  )
}
