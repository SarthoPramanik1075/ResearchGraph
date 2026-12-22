"use client"

import { useTransition } from "react"
import { Plus } from "lucide-react"

import { createNote } from "@/app/(app)/projects/[projectId]/notes/actions"
import { Button } from "@/components/ui/button"

export function NewNoteButton({ projectId }: { projectId: string }) {
  const [pending, startTransition] = useTransition()
  return (
    <Button
      disabled={pending}
      onClick={() => startTransition(() => createNote(projectId))}
    >
      <Plus aria-hidden /> {pending ? "Creating..." : "New note"}
    </Button>
  )
}
