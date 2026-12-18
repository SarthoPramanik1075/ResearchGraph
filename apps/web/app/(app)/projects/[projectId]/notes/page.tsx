import type { Metadata } from "next"
import { NotebookPen } from "lucide-react"

import { EmptyState } from "@/components/states/empty-state"
import { Button } from "@/components/ui/button"

export const metadata: Metadata = { title: "Notes" }

export default function NotesPage() {
  return (
    <EmptyState
      icon={NotebookPen}
      title="No notes yet"
      description="Keep short notes and tags for this project here."
      action={<Button disabled>New note (coming soon)</Button>}
    />
  )
}
