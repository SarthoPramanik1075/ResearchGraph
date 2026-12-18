import type { Metadata } from "next"
import { FileText } from "lucide-react"

import { EmptyState } from "@/components/states/empty-state"
import { Button } from "@/components/ui/button"

export const metadata: Metadata = { title: "Papers" }

export default function PapersPage() {
  return (
    <EmptyState
      icon={FileText}
      title="No papers yet"
      description="Add papers by search, DOI, arXiv ID, BibTeX or PDF upload."
      action={<Button disabled>Add papers (coming soon)</Button>}
    />
  )
}
