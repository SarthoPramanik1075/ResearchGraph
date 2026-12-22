"use server"

import { revalidatePath } from "next/cache"
import { redirect } from "next/navigation"

import { ApiError, apiJson, redirectIfSignedOut } from "@/lib/api"
import type { Note } from "@/lib/notes"

export type SaveState = { error: string | null; savedAt: string | null }

function explain(error: unknown, fallback: string) {
  redirectIfSignedOut(error)
  if (error instanceof ApiError) {
    if (error.status === 0)
      return "The server can't be reached. Your text is still here: try again in a minute."
    if (error.status === 404)
      return "This note no longer exists. Copy your text before leaving."
  }
  return fallback
}

function notesPath(projectId: string) {
  return `/projects/${projectId}/notes`
}

export async function createNote(projectId: string) {
  let note: Note
  try {
    note = await apiJson<Note>(
      `/projects/${encodeURIComponent(projectId)}/notes`,
      "POST",
      {}
    )
  } catch (error) {
    redirectIfSignedOut(error)
    throw error // shown by error.tsx, with a "Try again" button
  }
  revalidatePath(notesPath(projectId))
  redirect(`${notesPath(projectId)}?note=${note.id}`)
}

export async function saveNote(
  projectId: string,
  noteId: string,
  _: SaveState,
  form: FormData
): Promise<SaveState> {
  const tags = String(form.get("tags") ?? "")
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean)
  if (tags.length > 20)
    return { error: "A note can have at most 20 tags.", savedAt: null }
  if (tags.some((tag) => tag.length > 40))
    return {
      error: "Each tag can be at most 40 characters long.",
      savedAt: null,
    }
  const title = String(form.get("title") ?? "").trim()
  if (title.length > 200)
    return {
      error: "The title can be at most 200 characters long.",
      savedAt: null,
    }
  try {
    const note = await apiJson<Note>(
      `/notes/${encodeURIComponent(noteId)}`,
      "PATCH",
      { title, body: String(form.get("body") ?? ""), tags }
    )
    revalidatePath(notesPath(projectId))
    return { error: null, savedAt: note.updated_at }
  } catch (error) {
    return {
      error: explain(error, "The note wasn't saved. Please try again."),
      savedAt: null,
    }
  }
}

export async function deleteNote(
  projectId: string,
  noteId: string
): Promise<{ error: string | null }> {
  try {
    await apiJson(`/notes/${encodeURIComponent(noteId)}`, "DELETE")
  } catch (error) {
    return {
      error: explain(error, "The note wasn't deleted. Please try again."),
    }
  }
  revalidatePath(notesPath(projectId))
  redirect(notesPath(projectId))
}
