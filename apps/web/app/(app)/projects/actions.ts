"use server"

import { revalidatePath } from "next/cache"
import { redirect } from "next/navigation"

import { ApiError, apiJson, redirectIfSignedOut } from "@/lib/api"
import type { Project } from "@/lib/projects"

export type FormState = { error: string | null }

function readFields(form: FormData) {
  return {
    name: String(form.get("name") ?? "").trim(),
    description: String(form.get("description") ?? "").trim(),
  }
}

function explain(error: unknown): FormState {
  redirectIfSignedOut(error)
  if (error instanceof ApiError && error.status === 0) {
    return {
      error: "The server can't be reached. Please try again in a minute.",
    }
  }
  if (error instanceof ApiError && error.status === 404) {
    return { error: "This project no longer exists. Reload the page." }
  }
  return { error: "That didn't work. Please try again." }
}

export async function createProject(
  _: FormState,
  form: FormData
): Promise<FormState> {
  const fields = readFields(form)
  if (!fields.name) return { error: "Give the project a name." }
  let project: Project
  try {
    project = await apiJson<Project>("/projects", "POST", fields)
  } catch (error) {
    return explain(error)
  }
  revalidatePath("/", "layout")
  redirect(`/projects/${project.id}/papers`)
}

export async function renameProject(
  id: string,
  _: FormState,
  form: FormData
): Promise<FormState> {
  const fields = readFields(form)
  if (!fields.name) return { error: "Give the project a name." }
  try {
    await apiJson(`/projects/${encodeURIComponent(id)}`, "PATCH", fields)
  } catch (error) {
    return explain(error)
  }
  revalidatePath("/", "layout")
  return { error: null }
}

/** goToList: true when deleting from the project's own page, which is then gone. */
export async function deleteProject(
  id: string,
  goToList = false
): Promise<FormState> {
  try {
    await apiJson(`/projects/${encodeURIComponent(id)}`, "DELETE")
  } catch (error) {
    return explain(error)
  }
  revalidatePath("/", "layout")
  if (goToList) redirect("/projects")
  return { error: null }
}
