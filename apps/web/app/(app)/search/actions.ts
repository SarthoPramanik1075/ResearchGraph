"use server"

import { revalidatePath } from "next/cache"

import { ApiError, apiJson, redirectIfSignedOut } from "@/lib/api"

export type AddResult =
  | { status: "added" }
  | { status: "duplicate" }
  | { status: "error"; message: string }

export async function addPaper(
  projectId: string,
  openalexId: string
): Promise<AddResult> {
  try {
    await apiJson(`/projects/${encodeURIComponent(projectId)}/papers`, "POST", {
      openalex_id: openalexId,
    })
  } catch (error) {
    redirectIfSignedOut(error)
    if (error instanceof ApiError) {
      if (error.status === 409) return { status: "duplicate" }
      if (error.status === 404)
        return { status: "error", message: "This project no longer exists." }
      if (error.status === 0)
        return {
          status: "error",
          message: "The server can't be reached. Please try again in a minute.",
        }
      // OpenAlex problems come with a message written for the user.
      if ([422, 502, 503].includes(error.status))
        return { status: "error", message: error.message }
    }
    return { status: "error", message: "That didn't work. Please try again." }
  }
  revalidatePath(`/projects/${projectId}`, "layout")
  revalidatePath("/projects")
  return { status: "added" }
}
