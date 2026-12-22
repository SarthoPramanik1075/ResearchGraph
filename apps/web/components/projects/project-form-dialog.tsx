"use client"

import { useActionState, useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import type { FormState } from "@/app/(app)/projects/actions"

type ProjectFormDialogProps = {
  open: boolean
  onOpenChange: (open: boolean) => void
  title: string
  description: string
  submitLabel: string
  action: (state: FormState, form: FormData) => Promise<FormState>
  initial?: { name: string; description: string }
}

/** One form for "New project" and "Rename". */
export function ProjectFormDialog({
  open,
  onOpenChange,
  title,
  description,
  submitLabel,
  action,
  initial = { name: "", description: "" },
}: ProjectFormDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        {/* Mounted only while open, so the form starts fresh every time. */}
        {open && (
          <ProjectForm
            title={title}
            description={description}
            submitLabel={submitLabel}
            action={action}
            initial={initial}
            onDone={() => onOpenChange(false)}
          />
        )}
      </DialogContent>
    </Dialog>
  )
}

function ProjectForm({
  title,
  description,
  submitLabel,
  action,
  initial,
  onDone,
}: Omit<ProjectFormDialogProps, "open" | "onOpenChange" | "initial"> & {
  initial: { name: string; description: string }
  onDone: () => void
}) {
  const [state, submit, pending] = useActionState(action, { error: null })
  const [submitted, setSubmitted] = useState(false)

  // Close after a successful save. (A new project opens its page instead.)
  useEffect(() => {
    if (submitted && !pending && state.error === null) onDone()
  }, [submitted, pending, state, onDone])

  return (
    <form
      action={submit}
      onSubmit={() => setSubmitted(true)}
      className="grid gap-4"
    >
      <DialogHeader>
        <DialogTitle>{title}</DialogTitle>
        <DialogDescription>{description}</DialogDescription>
      </DialogHeader>
      <div className="grid gap-2">
        <Label htmlFor="project-name">Name</Label>
        <Input
          id="project-name"
          name="name"
          required
          maxLength={200}
          defaultValue={initial.name}
          autoFocus
        />
      </div>
      <div className="grid gap-2">
        <Label htmlFor="project-description">Description (optional)</Label>
        <Textarea
          id="project-description"
          name="description"
          maxLength={2000}
          rows={3}
          defaultValue={initial.description}
        />
      </div>
      {state.error && (
        <p role="alert" className="text-sm text-error">
          {state.error}
        </p>
      )}
      <DialogFooter>
        <DialogClose asChild>
          <Button type="button" variant="outline">
            Cancel
          </Button>
        </DialogClose>
        <Button type="submit" disabled={pending}>
          {pending ? "Saving..." : submitLabel}
        </Button>
      </DialogFooter>
    </form>
  )
}
