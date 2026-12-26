"use client"

import { useActionState, useState, useTransition } from "react"
import {
  FileSearch,
  FileX,
  MoreVertical,
  RotateCw,
  Tag,
  Trash2,
} from "lucide-react"

import {
  processPaper,
  removePaper,
  removePdf,
  setTags,
} from "@/app/(app)/projects/[projectId]/papers/actions"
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
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import type { Paper } from "@/lib/paper-format"

export function PaperMenu({
  projectId,
  paper,
}: {
  projectId: string
  paper: Paper
}) {
  const [tagging, setTagging] = useState(false)
  const [removing, setRemoving] = useState(false)
  const [removeError, setRemoveError] = useState<string | null>(null)
  const [removingPdf, setRemovingPdf] = useState(false)
  const [readError, setReadError] = useState<string | null>(null)
  const [pending, startTransition] = useTransition()

  function readAgain() {
    startTransition(async () => {
      const { error } = await processPaper(projectId, paper.id)
      // The menu is closed by then, so the message gets its own small dialog.
      if (error) setReadError(error)
    })
  }

  function confirmRemovePdf() {
    startTransition(async () => {
      const { error } = await removePdf(projectId, paper.id)
      if (error) setRemoveError(error)
      else setRemovingPdf(false)
    })
  }

  function confirmRemove() {
    startTransition(async () => {
      const { error } = await removePaper(projectId, paper.id)
      if (error) setRemoveError(error)
      else setRemoving(false)
    })
  }

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`Actions for “${paper.title}”`}
          >
            <MoreVertical />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem onSelect={() => setTagging(true)}>
            <Tag aria-hidden /> Edit tags
          </DropdownMenuItem>
          {!paper.has_pdf && paper.status === "none" && (
            <DropdownMenuItem disabled={pending} onSelect={readAgain}>
              <FileSearch aria-hidden /> Find free PDF
            </DropdownMenuItem>
          )}
          {paper.has_pdf && paper.status === "ready" && (
            <DropdownMenuItem disabled={pending} onSelect={readAgain}>
              <RotateCw aria-hidden /> Read again
            </DropdownMenuItem>
          )}
          {paper.has_pdf && (
            <DropdownMenuItem
              onSelect={() => {
                setRemoveError(null)
                setRemovingPdf(true)
              }}
            >
              <FileX aria-hidden /> Remove PDF
            </DropdownMenuItem>
          )}
          <DropdownMenuItem
            variant="destructive"
            onSelect={() => {
              setRemoveError(null)
              setRemoving(true)
            }}
          >
            <Trash2 aria-hidden /> Remove
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <Dialog open={tagging} onOpenChange={setTagging}>
        <DialogContent>
          {/* Mounted only while open, so it starts from the saved tags. */}
          {tagging && (
            <TagsForm
              projectId={projectId}
              paper={paper}
              onDone={() => setTagging(false)}
            />
          )}
        </DialogContent>
      </Dialog>

      <AlertDialog
        open={readError !== null}
        onOpenChange={(open) => !open && setReadError(null)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>The paper wasn&rsquo;t queued</AlertDialogTitle>
            <AlertDialogDescription>{readError}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Close</AlertDialogCancel>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <AlertDialog open={removingPdf} onOpenChange={setRemovingPdf}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Remove the PDF?</AlertDialogTitle>
            <AlertDialogDescription>
              The paper stays in the project; only its PDF is removed. You can
              add a PDF again later.
            </AlertDialogDescription>
          </AlertDialogHeader>
          {removeError && (
            <p role="alert" className="text-sm text-error">
              {removeError}
            </p>
          )}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={pending}>Cancel</AlertDialogCancel>
            <Button
              variant="destructive"
              disabled={pending}
              onClick={confirmRemovePdf}
            >
              {pending ? "Removing..." : "Remove PDF"}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <AlertDialog open={removing} onOpenChange={setRemoving}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Remove this paper?</AlertDialogTitle>
            <AlertDialogDescription>
              &ldquo;{paper.title}&rdquo;, its tags and its PDF will be removed
              from this project. You can add it again later.
            </AlertDialogDescription>
          </AlertDialogHeader>
          {removeError && (
            <p role="alert" className="text-sm text-error">
              {removeError}
            </p>
          )}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={pending}>Cancel</AlertDialogCancel>
            {/* A plain button, so the dialog stays open until removing finishes. */}
            <Button
              variant="destructive"
              disabled={pending}
              onClick={confirmRemove}
            >
              {pending ? "Removing..." : "Remove paper"}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}

function TagsForm({
  projectId,
  paper,
  onDone,
}: {
  projectId: string
  paper: Paper
  onDone: () => void
}) {
  const [state, action, pending] = useActionState(
    async (previous: { error: string | null }, form: FormData) => {
      const result = await setTags(projectId, paper.id, previous, form)
      if (!result.error) onDone()
      return result
    },
    { error: null }
  )

  return (
    <form action={action} className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>Edit tags</DialogTitle>
        <DialogDescription className="line-clamp-2">
          {paper.title}
        </DialogDescription>
      </DialogHeader>
      <div className="flex flex-col gap-2">
        <Label htmlFor="tags">Tags, separated by commas</Label>
        <Input
          id="tags"
          name="tags"
          defaultValue={paper.tags.join(", ")}
          placeholder="For example: baseline, vision"
          autoFocus
        />
      </div>
      {state.error && (
        <p role="alert" className="text-sm text-error">
          {state.error}
        </p>
      )}
      <DialogFooter>
        <Button type="submit" disabled={pending}>
          {pending ? "Saving..." : "Save"}
        </Button>
      </DialogFooter>
    </form>
  )
}
