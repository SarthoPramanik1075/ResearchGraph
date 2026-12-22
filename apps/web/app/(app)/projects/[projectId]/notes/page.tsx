import type { Metadata } from "next"
import Link from "next/link"
import { NotebookPen } from "lucide-react"

import { NewNoteButton } from "@/components/notes/new-note-button"
import { NoteEditor } from "@/components/notes/note-editor"
import { EmptyState } from "@/components/states/empty-state"
import { Badge } from "@/components/ui/badge"
import { redirectIfSignedOut } from "@/lib/api"
import { getNotes, type Note } from "@/lib/notes"
import { cn } from "@/lib/utils"

export const metadata: Metadata = { title: "Notes" }

type Params = Record<string, string | string[] | undefined>

function one(value: string | string[] | undefined) {
  return Array.isArray(value) ? value[0] : value
}

export default async function NotesPage({
  params,
  searchParams,
}: {
  params: Promise<{ projectId: string }>
  searchParams: Promise<Params>
}) {
  const { projectId } = await params
  const query = await searchParams
  const selectedId = one(query.note)
  const tag = one(query.tag)?.trim() || undefined

  let notes: Note[]
  try {
    notes = await getNotes(projectId)
  } catch (error) {
    redirectIfSignedOut(error)
    throw error // shown by error.tsx, with a "Try again" button
  }

  if (notes.length === 0) {
    return (
      <EmptyState
        icon={NotebookPen}
        title="No notes yet"
        description="Keep reading notes, ideas and questions for this review here, with tags to find them again."
        action={<NewNoteButton projectId={projectId} />}
      />
    )
  }

  const base = `/projects/${projectId}/notes`
  const link = (next: { note?: string; tag?: string }) => {
    const search = new URLSearchParams()
    if (next.tag) search.set("tag", next.tag)
    if (next.note) search.set("note", next.note)
    return search.size ? `${base}?${search}` : base
  }

  // Every tag once, in the case it was first written; sorted for finding.
  const allTags = [
    ...new Map(
      notes.flatMap((n) => n.tags).map((t) => [t.toLocaleLowerCase(), t])
    ).values(),
  ].sort((a, b) => a.localeCompare(b))
  const shown = tag
    ? notes.filter((n) =>
        n.tags.some((t) => t.toLocaleLowerCase() === tag.toLocaleLowerCase())
      )
    : notes
  const selected = notes.find((n) => n.id === selectedId)

  return (
    <div className="grid gap-6 md:grid-cols-[18rem_1fr]">
      <aside aria-label="Notes" className="flex flex-col gap-4">
        <NewNoteButton projectId={projectId} />
        {allTags.length > 0 && (
          <nav aria-label="Filter by tag" className="flex flex-wrap gap-1">
            <Badge variant={tag ? "outline" : "default"} asChild>
              <Link href={link({ note: selectedId })}>All</Link>
            </Badge>
            {allTags.map((t) => {
              const active = t.toLocaleLowerCase() === tag?.toLocaleLowerCase()
              return (
                <Badge
                  key={t}
                  variant={active ? "default" : "secondary"}
                  asChild
                >
                  <Link
                    href={link({ tag: t, note: selectedId })}
                    aria-current={active ? "true" : undefined}
                  >
                    {t}
                  </Link>
                </Badge>
              )
            })}
          </nav>
        )}
        <ul className="flex flex-col gap-1">
          {shown.length === 0 && (
            <li className="text-sm text-muted-foreground">
              No notes with this tag.
            </li>
          )}
          {shown.map((note) => (
            <li key={note.id}>
              <Link
                href={link({ note: note.id, tag })}
                aria-current={note.id === selectedId ? "page" : undefined}
                className={cn(
                  "flex flex-col gap-0.5 rounded-md px-3 py-2 hover:bg-muted",
                  note.id === selectedId && "bg-muted"
                )}
              >
                <span className="truncate font-medium">
                  {note.title || "Untitled note"}
                </span>
                <span className="line-clamp-1 text-sm text-muted-foreground">
                  {note.body.trim().split("\n")[0] || "No text yet"}
                </span>
                <span className="text-xs text-muted-foreground">
                  {new Date(note.updated_at).toLocaleDateString("en-GB", {
                    day: "numeric",
                    month: "short",
                    year: "numeric",
                  })}
                  {note.tags.length > 0 && ` · ${note.tags.join(", ")}`}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </aside>

      <section aria-label="Note">
        {selected ? (
          // A new key starts a fresh form when another note is chosen.
          <NoteEditor key={selected.id} note={selected} />
        ) : (
          <EmptyState
            icon={NotebookPen}
            title={
              selectedId ? "This note doesn't exist any more" : "Choose a note"
            }
            description="Pick a note on the left, or create a new one."
          />
        )}
      </section>
    </div>
  )
}
