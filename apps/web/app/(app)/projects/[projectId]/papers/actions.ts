"use server"

import { revalidatePath } from "next/cache"

import { ApiError, apiJson, redirectIfSignedOut } from "@/lib/api"

/** The most IDs that one paste may hold. Each one is a separate free lookup. */
const MAX_IDS = 20

export type IdResult = {
  id: string
  status: "added" | "duplicate" | "error"
  message?: string
}

export type AddByIdsState = {
  error: string | null
  results: IdResult[]
}

function refresh(projectId: string) {
  revalidatePath(`/projects/${projectId}`, "layout")
  revalidatePath("/projects")
}

function message(error: unknown, fallback: string) {
  redirectIfSignedOut(error)
  if (error instanceof ApiError) {
    if (error.status === 0)
      return "The server can't be reached. Please try again in a minute."
    // These come with a message written for the user.
    if ([404, 422, 502, 503].includes(error.status) && error.message)
      return error.message
  }
  return fallback
}

export async function addByIds(
  projectId: string,
  _: AddByIdsState,
  form: FormData
): Promise<AddByIdsState> {
  const ids = [
    ...new Set(
      String(form.get("ids") ?? "")
        .split(/[\s,]+/)
        .map((id) => id.trim())
        .filter(Boolean)
    ),
  ]
  if (ids.length === 0)
    return { error: "Paste at least one DOI or arXiv ID.", results: [] }
  if (ids.length > MAX_IDS)
    return {
      error: `Paste at most ${MAX_IDS} IDs at a time. For more, use a BibTeX file.`,
      results: [],
    }

  const results: IdResult[] = []
  // One after another: OpenAlex allows a limited number of requests per second.
  for (const id of ids) {
    try {
      await apiJson(
        `/projects/${encodeURIComponent(projectId)}/papers`,
        "POST",
        {
          identifier: id,
        }
      )
      results.push({ id, status: "added" })
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        results.push({ id, status: "duplicate" })
      } else {
        results.push({
          id,
          status: "error",
          message: message(error, "That didn't work. Please try again."),
        })
      }
    }
  }
  if (results.some((r) => r.status === "added")) refresh(projectId)
  return { error: null, results }
}

export async function setTags(
  projectId: string,
  paperId: string,
  _: { error: string | null },
  form: FormData
): Promise<{ error: string | null }> {
  const tags = String(form.get("tags") ?? "")
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean)
  if (tags.length > 20) return { error: "A paper can have at most 20 tags." }
  if (tags.some((tag) => tag.length > 40))
    return { error: "Each tag can be at most 40 characters long." }
  try {
    await apiJson(`/papers/${encodeURIComponent(paperId)}`, "PATCH", { tags })
  } catch (error) {
    return {
      error: message(error, "The tags weren't saved. Please try again."),
    }
  }
  refresh(projectId)
  return { error: null }
}

export async function removePaper(
  projectId: string,
  paperId: string
): Promise<{ error: string | null }> {
  try {
    await apiJson(`/papers/${encodeURIComponent(paperId)}`, "DELETE")
  } catch (error) {
    return {
      error: message(error, "The paper wasn't removed. Please try again."),
    }
  }
  refresh(projectId)
  return { error: null }
}

const MAX_BIBTEX_BYTES = 1_000_000

export type ImportState = {
  error: string | null
  summary: {
    added: number
    already_here: number
    problems: { entry: string; reason: string }[]
    note: string | null
  } | null
}

export async function importBibtex(
  projectId: string,
  _: ImportState,
  form: FormData
): Promise<ImportState> {
  const file = form.get("file")
  if (!(file instanceof File) || file.size === 0)
    return { error: "Choose a .bib file.", summary: null }
  if (file.size > MAX_BIBTEX_BYTES)
    return {
      error: "This file is over 1 MB. Split it into smaller files.",
      summary: null,
    }
  let text: string
  try {
    text = await file.text()
  } catch {
    return { error: "This file couldn't be read.", summary: null }
  }
  try {
    const summary = await apiJson<NonNullable<ImportState["summary"]>>(
      `/projects/${encodeURIComponent(projectId)}/papers/bibtex`,
      "POST",
      { bibtex: text }
    )
    if (summary.added > 0) refresh(projectId)
    return { error: null, summary }
  } catch (error) {
    return {
      error: message(error, "The import didn't work. Please try again."),
      summary: null,
    }
  }
}

export async function removePdf(
  projectId: string,
  paperId: string
): Promise<{ error: string | null }> {
  try {
    await apiJson(`/papers/${encodeURIComponent(paperId)}/file`, "DELETE")
  } catch (error) {
    return {
      error: message(error, "The PDF wasn't removed. Please try again."),
    }
  }
  refresh(projectId)
  return { error: null }
}

/** Puts the paper in line to be read (again): Retry, Read, or Read again. */
export async function processPaper(
  projectId: string,
  paperId: string
): Promise<{ error: string | null }> {
  try {
    await apiJson(`/papers/${encodeURIComponent(paperId)}/process`, "POST")
  } catch (error) {
    return {
      error: message(error, "That didn't work. Please try again."),
    }
  }
  refresh(projectId)
  return { error: null }
}

/** "Yes, this PDF is this paper", after the worker warned that its title wasn't found. */
export async function confirmPdf(
  projectId: string,
  paperId: string
): Promise<{ error: string | null }> {
  try {
    await apiJson(`/papers/${encodeURIComponent(paperId)}/confirm-pdf`, "POST")
  } catch (error) {
    return {
      error: message(error, "That didn't work. Please try again."),
    }
  }
  refresh(projectId)
  return { error: null }
}
