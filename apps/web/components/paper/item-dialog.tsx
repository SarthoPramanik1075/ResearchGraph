"use client"

import { useState, useTransition } from "react"

import type {
  ItemInput,
  ItemResult,
} from "@/app/(app)/projects/[projectId]/papers/[paperId]/actions"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"

/** Add an item to a field, or edit one: a value, and optionally its source. */
export function ItemDialog({
  title,
  trigger,
  initial,
  pageCount,
  onSave,
}: {
  title: string
  trigger: React.ReactNode
  initial?: { value: string; quote: string | null; page: number | null }
  pageCount: number | null
  onSave: (input: ItemInput) => Promise<ItemResult>
}) {
  const [open, setOpen] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [pending, startTransition] = useTransition()

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const input: ItemInput = {
      value: String(form.get("value") ?? ""),
      quote: String(form.get("quote") ?? ""),
      page: String(form.get("page") ?? ""),
    }
    startTransition(async () => {
      setError(null)
      const result = await onSave(input)
      if (result.error) setError(result.error)
      else setOpen(false)
    })
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next)
        setError(null)
      }}
    >
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>
            The source is optional. If you give one, it is checked against the
            PDF like the AI’s quotes, and shown as found or unverified.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={submit} className="flex flex-col gap-4">
          <div className="flex flex-col gap-2">
            <Label htmlFor="item-value">Value</Label>
            <Textarea
              id="item-value"
              name="value"
              required
              maxLength={1000}
              rows={2}
              defaultValue={initial?.value}
            />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="item-quote">Quote from the paper</Label>
            <Textarea
              id="item-quote"
              name="quote"
              maxLength={2000}
              rows={3}
              placeholder="Copy one sentence from the PDF, word for word."
              defaultValue={initial?.quote ?? ""}
            />
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="item-page">Page</Label>
            <Input
              id="item-page"
              name="page"
              type="number"
              min={1}
              max={pageCount ?? undefined}
              className="w-28"
              defaultValue={initial?.page ?? ""}
            />
            <p className="text-xs text-muted-foreground">
              The page in the PDF viewer, counting the first page as 1.
            </p>
          </div>
          {error && (
            <p role="alert" className="text-sm text-error">
              {error}
            </p>
          )}
          <DialogFooter>
            <Button type="submit" disabled={pending}>
              {pending ? "Saving…" : "Save"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
