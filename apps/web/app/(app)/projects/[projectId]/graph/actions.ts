"use server"

import { revalidatePath } from "next/cache"

import { ApiError, apiJson, redirectIfSignedOut } from "@/lib/api"
import type { EntityDetail, Item, MergeSuggestion } from "@/lib/paper-format"
import { getItems } from "@/lib/papers"

export type Result<T> = { data: T; error: null } | { data: null; error: string }

function problem(error: unknown): { data: null; error: string } {
  redirectIfSignedOut(error)
  if (error instanceof ApiError) {
    if (error.status === 0)
      return {
        data: null,
        error: "The server can't be reached. Please try again in a minute.",
      }
    // 404 and 422 come with a message written for the user.
    if (
      [404, 422].includes(error.status) &&
      error.message !== "Something went wrong."
    )
      return { data: null, error: error.message }
  }
  return { data: null, error: "That didn't work. Please try again." }
}

async function attempt<T>(work: () => Promise<T>): Promise<Result<T>> {
  try {
    return { data: await work(), error: null }
  } catch (error) {
    return problem(error)
  }
}

const base = (projectId: string) => `/projects/${encodeURIComponent(projectId)}`

export async function loadEntity(projectId: string, entityId: string) {
  return attempt(() =>
    apiJson<EntityDetail>(
      `${base(projectId)}/entities/${encodeURIComponent(entityId)}`
    )
  )
}

/** A paper's method items, for its panel: methods aren't nodes. */
export async function loadMethod(paperId: string) {
  return attempt(async () =>
    (await getItems(paperId)).filter((item: Item) => item.field === "method")
  )
}

export async function loadSuggestions(projectId: string) {
  return attempt(() =>
    apiJson<MergeSuggestion[]>(`${base(projectId)}/merge-suggestions`)
  )
}

/** b joins a; a's name stays. */
export async function mergeNames(projectId: string, a: string, b: string) {
  const result = await attempt(() =>
    apiJson<void>(`${base(projectId)}/merges`, "POST", { a, b })
  )
  revalidatePath(`/projects/${projectId}/graph`)
  return result
}

export async function rejectMerge(projectId: string, a: string, b: string) {
  const result = await attempt(() =>
    apiJson<void>(`${base(projectId)}/merge-rejections`, "POST", { a, b })
  )
  revalidatePath(`/projects/${projectId}/graph`)
  return result
}

/** The name shown: one of the entity's spellings. */
export async function renameEntity(
  projectId: string,
  entityId: string,
  name: string
) {
  const result = await attempt(() =>
    apiJson<EntityDetail>(
      `${base(projectId)}/entities/${encodeURIComponent(entityId)}`,
      "PATCH",
      { name }
    )
  )
  revalidatePath(`/projects/${projectId}/graph`)
  return result
}
