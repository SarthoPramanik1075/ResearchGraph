"use client"

import { useState, useTransition } from "react"
import Link from "next/link"
import { ChevronDown, Plus } from "lucide-react"

import { addPaper, type AddResult } from "@/app/(app)/search/actions"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

type ProjectChoice = { id: string; name: string }

export function AddToProject({
  openalexId,
  title,
  projects,
  target,
}: {
  openalexId: string
  title: string
  projects: ProjectChoice[]
  /** The project the search was opened from: one click adds to it. */
  target?: ProjectChoice
}) {
  const [result, setResult] = useState<
    (AddResult & { project: ProjectChoice }) | null
  >(null)
  const [pending, startTransition] = useTransition()

  function add(project: ProjectChoice) {
    setResult(null)
    startTransition(async () => {
      setResult({ ...(await addPaper(project.id, openalexId)), project })
    })
  }

  if (projects.length === 0) {
    return (
      <Button asChild variant="outline" size="sm">
        <Link href="/projects">Create a project first</Link>
      </Button>
    )
  }

  return (
    <div className="flex flex-col items-end gap-1">
      {target ? (
        <Button
          variant="outline"
          size="sm"
          disabled={pending}
          onClick={() => add(target)}
          aria-label={`Add “${title}” to ${target.name}`}
        >
          <Plus aria-hidden />
          {pending ? "Adding..." : "Add"}
        </Button>
      ) : (
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              variant="outline"
              size="sm"
              disabled={pending}
              aria-label={`Add “${title}” to a project`}
            >
              <Plus aria-hidden />
              {pending ? "Adding..." : "Add to project"}
              <ChevronDown aria-hidden />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="max-w-72">
            <DropdownMenuLabel>Add to</DropdownMenuLabel>
            {projects.map((project) => (
              <DropdownMenuItem key={project.id} onSelect={() => add(project)}>
                <span className="truncate">{project.name}</span>
              </DropdownMenuItem>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>
      )}
      <p aria-live="polite" className="max-w-56 text-right text-sm">
        {result?.status === "added" && (
          <span className="text-success">
            Added to{" "}
            <Link
              href={`/projects/${result.project.id}/papers`}
              className="underline underline-offset-4"
            >
              {result.project.name}
            </Link>
          </span>
        )}
        {result?.status === "duplicate" && (
          <span className="text-muted-foreground">
            Already in {result.project.name}
          </span>
        )}
        {result?.status === "error" && (
          <span className="text-error">{result.message}</span>
        )}
      </p>
    </div>
  )
}
