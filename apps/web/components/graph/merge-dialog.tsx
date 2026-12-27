"use client"

import { Suspense, use, useState, useTransition } from "react"
import { ArrowLeftRight, Check, GitMerge, RotateCw, X } from "lucide-react"

import {
  loadSuggestions,
  mergeNames,
  rejectMerge,
  type Result,
} from "@/app/(app)/projects/[projectId]/graph/actions"
import { KindMark } from "@/components/graph/kind-mark"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Skeleton } from "@/components/ui/skeleton"
import type { MergeSuggestion } from "@/lib/paper-format"

const WHY: Record<MergeSuggestion["reason"], string> = {
  abbreviation: "One is the other's abbreviation, in brackets",
  initials: "One is made of the other's initials",
  variant: "One is a version of the other",
}

const papers = (n: number) => `${n} paper${n === 1 ? "" : "s"}`

/** "Merge names (N)": the suggested merges, accepted or rejected one by one. */
export function MergeDialog({
  projectId,
  pending,
  onChanged,
}: {
  projectId: string
  pending: number
  onChanged: () => void
}) {
  const [list, setList] = useState<Promise<Result<MergeSuggestion[]>> | null>(
    null
  )

  return (
    <Dialog
      open={list !== null}
      onOpenChange={(open) => setList(open ? loadSuggestions(projectId) : null)}
    >
      <Button
        variant={pending > 0 ? "default" : "outline"}
        disabled={pending === 0}
        onClick={() => setList(loadSuggestions(projectId))}
        title={pending === 0 ? "No names look alike right now." : undefined}
      >
        <GitMerge aria-hidden />
        Merge names ({pending})
      </Button>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Merge names</DialogTitle>
          <DialogDescription>
            These look like the same thing written differently. Merging joins
            their papers into one node. Check each one: a merge can&apos;t be
            undone yet.
          </DialogDescription>
        </DialogHeader>
        {list && (
          <Suspense
            fallback={
              <div role="status" className="flex flex-col gap-3">
                <span className="sr-only">Loading suggestions</span>
                <Skeleton className="h-20 w-full" />
                <Skeleton className="h-20 w-full" />
              </div>
            }
          >
            <Suggestions
              projectId={projectId}
              list={list}
              retry={() => setList(loadSuggestions(projectId))}
              onChanged={onChanged}
            />
          </Suspense>
        )}
      </DialogContent>
    </Dialog>
  )
}

function Suggestions({
  projectId,
  list,
  retry,
  onChanged,
}: {
  projectId: string
  list: Promise<Result<MergeSuggestion[]>>
  retry: () => void
  onChanged: () => void
}) {
  const result = use(list)
  // Pairs already handled here, shown as done until the dialog closes.
  const [done, setDone] = useState<Record<string, "merged" | "rejected">>({})

  if (result.error !== null)
    return (
      <div className="flex flex-col items-start gap-3 text-sm">
        <p>{result.error}</p>
        <Button size="sm" variant="outline" onClick={retry}>
          <RotateCw aria-hidden />
          Try again
        </Button>
      </div>
    )
  if (result.data.length === 0)
    return (
      <p className="py-6 text-center text-sm text-muted-foreground">
        No names look alike right now.
      </p>
    )

  return (
    <ul className="-mx-1 flex max-h-[60vh] flex-col gap-3 overflow-y-auto px-1">
      {result.data.map((s) => {
        const key = `${s.a.id}:${s.b.id}`
        return (
          <Row
            key={key}
            projectId={projectId}
            suggestion={s}
            done={done[key]}
            onDone={(outcome) => {
              setDone((d) => ({ ...d, [key]: outcome }))
              onChanged()
            }}
          />
        )
      })}
    </ul>
  )
}

function Row({
  projectId,
  suggestion: s,
  done,
  onDone,
}: {
  projectId: string
  suggestion: MergeSuggestion
  done: "merged" | "rejected" | undefined
  onDone: (outcome: "merged" | "rejected") => void
}) {
  const [error, setError] = useState<string | null>(null)
  const [pending, start] = useTransition()
  // Another merge in this list may already have used one of these names.
  const run = (outcome: "merged" | "rejected") =>
    start(async () => {
      setError(null)
      const act = outcome === "merged" ? mergeNames : rejectMerge
      const { error } = await act(projectId, s.a.id, s.b.id)
      if (error) setError(error)
      else onDone(outcome)
    })

  return (
    <li className="flex flex-col gap-3 rounded-lg border p-4">
      <span className="flex items-center gap-1.5 text-xs font-medium tracking-wide text-muted-foreground uppercase">
        <KindMark kind={s.type} className="size-2.5" />
        {s.type}
      </span>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <Name name={s.a.name} count={s.a.papers} />
        <ArrowLeftRight
          aria-label="and"
          className="size-4 text-muted-foreground"
        />
        <Name name={s.b.name} count={s.b.papers} />
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <span className="mr-auto text-sm text-muted-foreground">
          Why: {WHY[s.reason]}
        </span>
        {done ? (
          <span className="flex items-center gap-1 text-sm text-muted-foreground">
            {done === "merged" ? (
              <>
                <Check aria-hidden className="size-4 text-success" />
                Merged into “{s.a.name}”
              </>
            ) : (
              <>
                <X aria-hidden className="size-4" />
                Kept apart
              </>
            )}
          </span>
        ) : (
          <>
            <Button size="sm" disabled={pending} onClick={() => run("merged")}>
              Merge
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={pending}
              onClick={() => run("rejected")}
            >
              Not the same
            </Button>
          </>
        )}
      </div>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </li>
  )
}

function Name({ name, count }: { name: string; count: number }) {
  return (
    <span>
      <span className="font-medium">“{name}”</span>{" "}
      <span className="text-sm text-muted-foreground">({papers(count)})</span>
    </span>
  )
}
