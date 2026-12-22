"use client"

import { useActionState, useEffect, useState, useTransition } from "react"
import { Trash2 } from "lucide-react"

import {
  deleteNote,
  saveNote,
  type SaveState,
} from "@/app/(app)/projects/[projectId]/notes/actions"
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import type { Note } from "@/lib/notes"

export function NoteEditor({ note }: { note: Note }) {
  const [dirty, setDirty] = useState(false)
  const [state, action, saving] = useActionState(
    async (previous: SaveState, form: FormData) => {
      const result = await saveNote(note.project_id, note.id, previous, form)
      if (!result.error) setDirty(false)
      return result
    },
    { error: null, savedAt: null }
  )
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState<string | null>(null)
  const [pending, startTransition] = useTransition()

  // Ask before closing the tab with unsaved changes.
  useEffect(() => {
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener("beforeunload", warn)
    return () => window.removeEventListener("beforeunload", warn)
  }, [dirty])

  function confirmDelete() {
    startTransition(async () => {
      const { error } = await deleteNote(note.project_id, note.id)
      if (error) setDeleteError(error)
    })
  }

  const status = dirty
    ? "Unsaved changes"
    : state.savedAt
      ? "Saved"
      : `Last changed ${new Date(note.updated_at).toLocaleString("en-GB", {
          dateStyle: "medium",
          timeStyle: "short",
        })}`

  return (
    <form
      action={action}
      onChange={() => setDirty(true)}
      className="flex flex-col gap-4"
    >
      <div className="flex flex-col gap-2">
        <Label htmlFor="note-title">Title</Label>
        <Input
          id="note-title"
          name="title"
          maxLength={200}
          defaultValue={note.title}
          placeholder="Untitled note"
        />
      </div>
      <div className="flex flex-col gap-2">
        <Label htmlFor="note-tags">Tags, separated by commas</Label>
        <Input
          id="note-tags"
          name="tags"
          defaultValue={note.tags.join(", ")}
          placeholder="For example: to read, method"
        />
      </div>
      <div className="flex flex-col gap-2">
        <Label htmlFor="note-body">Note</Label>
        <Textarea
          id="note-body"
          name="body"
          rows={16}
          maxLength={100_000}
          defaultValue={note.body}
          className="min-h-64 text-base"
        />
      </div>
      {state.error && (
        <p role="alert" className="text-sm text-error">
          {state.error}
        </p>
      )}
      <div className="flex items-center justify-between gap-4">
        <p aria-live="polite" className="text-sm text-muted-foreground">
          {status}
        </p>
        <div className="flex gap-2">
          <Button
            type="button"
            variant="outline"
            onClick={() => {
              setDeleteError(null)
              setDeleting(true)
            }}
          >
            <Trash2 aria-hidden /> Delete
          </Button>
          <Button type="submit" disabled={saving}>
            {saving ? "Saving..." : "Save"}
          </Button>
        </div>
      </div>

      <AlertDialog open={deleting} onOpenChange={setDeleting}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete this note?</AlertDialogTitle>
            <AlertDialogDescription>
              &ldquo;{note.title || "Untitled note"}&rdquo; will be deleted. You
              can&apos;t undo it.
            </AlertDialogDescription>
          </AlertDialogHeader>
          {deleteError && (
            <p role="alert" className="text-sm text-error">
              {deleteError}
            </p>
          )}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={pending}>Cancel</AlertDialogCancel>
            <Button
              type="button"
              variant="destructive"
              disabled={pending}
              onClick={confirmDelete}
            >
              {pending ? "Deleting..." : "Delete note"}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </form>
  )
}
