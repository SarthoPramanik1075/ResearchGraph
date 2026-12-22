"use client"

import { useActionState, useState } from "react"
import Form from "next/form"
import { Plus, Search } from "lucide-react"

import {
  addByIds,
  type AddByIdsState,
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

const EMPTY: AddByIdsState = { error: null, results: [] }

export function AddPapersDialog({ projectId }: { projectId: string }) {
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
            Find papers in OpenAlex, or paste their DOIs or arXiv IDs. BibTeX
            and PDF upload come next.
          </DialogDescription>
        </DialogHeader>
        <Tabs defaultValue="search">
          <TabsList>
            <TabsTrigger value="search">Search</TabsTrigger>
            <TabsTrigger value="ids">DOI / arXiv</TabsTrigger>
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
