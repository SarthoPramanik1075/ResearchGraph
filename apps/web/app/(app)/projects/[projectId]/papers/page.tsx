import type { Metadata } from "next"
import { Download, FileText } from "lucide-react"

import { AddPapersDialog } from "@/components/papers/add-papers-dialog"
import { PapersTable } from "@/components/papers/papers-table"
import { EmptyState } from "@/components/states/empty-state"
import { Button } from "@/components/ui/button"
import { apiJson, redirectIfSignedOut } from "@/lib/api"
import type { Paper, Usage } from "@/lib/paper-format"
import { getPapers } from "@/lib/papers"

export const metadata: Metadata = { title: "Papers" }

export default async function PapersPage({
  params,
}: {
  params: Promise<{ projectId: string }>
}) {
  const { projectId } = await params
  let papers: Paper[]
  let usage: Usage | null
  try {
    ;[papers, usage] = await Promise.all([
      getPapers(projectId),
      // Only shown as a hint, so the page still works if it fails.
      apiJson<Usage>("/me/usage").catch(() => null),
    ])
  } catch (error) {
    redirectIfSignedOut(error)
    throw error // shown by error.tsx, with a "Try again" button
  }

  const addButton = <AddPapersDialog projectId={projectId} usage={usage} />

  if (papers.length === 0) {
    return (
      <EmptyState
        icon={FileText}
        title="No papers yet"
        description="Search OpenAlex, paste DOIs or arXiv IDs, import a BibTeX file, or upload PDFs to add papers to this project."
        action={addButton}
      />
    )
  }

  return (
    <PapersTable
      projectId={projectId}
      papers={papers}
      actions={
        <>
          <Button asChild variant="outline">
            {/* A plain link: the browser downloads the file the route sends. */}
            <a href={`/projects/${projectId}/bibtex`} download>
              <Download aria-hidden /> Export BibTeX
            </a>
          </Button>
          {addButton}
        </>
      }
    />
  )
}
