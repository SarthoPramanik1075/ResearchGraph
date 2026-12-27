"use server"

import { revalidatePath } from "next/cache"

import { ApiError, apiJson, redirectIfSignedOut } from "@/lib/api"
import type { FieldName } from "@/lib/paper-format"

export type ItemResult = { error: string | null }

/** What the user typed in the item dialog. */
export type ItemInput = {
  value: string
  /** Both empty: no source. */
  quote: string
  page: string
}

function refresh(projectId: string, paperId: string) {
  revalidatePath(`/projects/${projectId}/papers/${paperId}`)
  revalidatePath(`/projects/${projectId}/papers`)
}

function problem(error: unknown): ItemResult {
  redirectIfSignedOut(error)
  if (error instanceof ApiError) {
    if (error.status === 0)
      return {
        error: "The server can't be reached. Please try again in a minute.",
      }
    // 404, 409 and 422 come with a message written for the user.
    if (
      [404, 409, 422].includes(error.status) &&
      error.message !== "Something went wrong."
    )
      return { error: error.message }
  }
  return { error: "That didn't work. Please try again." }
}

/** Checks the form; returns the source to send, or an error. */
function source(
  input: ItemInput
): { quote: string | null; page: number | null } | { error: string } {
  const quote = input.quote.trim()
  const pageText = input.page.trim()
  if (!quote && !pageText) return { quote: null, page: null }
  if (!quote || !pageText)
    return { error: "Give the quote and its page together, or neither." }
  const page = Number(pageText)
  if (!Number.isInteger(page) || page < 1)
    return { error: "The page must be a whole number, 1 or more." }
  if (quote.length > 2000) return { error: "The quote is too long." }
  return { quote, page }
}

function value(input: ItemInput): string | { error: string } {
  const text = input.value.trim()
  if (!text) return { error: "Write a value." }
  if (text.length > 1000) return { error: "The value is too long." }
  return text
}

export async function addItem(
  projectId: string,
  paperId: string,
  field: FieldName,
  input: ItemInput
): Promise<ItemResult> {
  const checkedValue = value(input)
  if (typeof checkedValue !== "string") return checkedValue
  const checkedSource = source(input)
  if ("error" in checkedSource) return checkedSource
  try {
    await apiJson(`/papers/${encodeURIComponent(paperId)}/items`, "POST", {
      field,
      value: checkedValue,
      ...(checkedSource.quote === null ? {} : checkedSource),
    })
  } catch (error) {
    return problem(error)
  }
  refresh(projectId, paperId)
  return { error: null }
}

export async function changeItem(
  projectId: string,
  paperId: string,
  itemId: string,
  before: { value: string; quote: string | null; page: number | null },
  input: ItemInput
): Promise<ItemResult> {
  const checkedValue = value(input)
  if (typeof checkedValue !== "string") return checkedValue
  const checkedSource = source(input)
  if ("error" in checkedSource) return checkedSource
  const changes: Record<string, unknown> = {}
  if (checkedValue !== before.value) changes.value = checkedValue
  // The source is sent only when it changed: the API checks it again.
  if (
    checkedSource.quote !== before.quote ||
    checkedSource.page !== before.page
  )
    Object.assign(changes, checkedSource)
  if (Object.keys(changes).length === 0) return { error: null }
  try {
    await apiJson(`/items/${encodeURIComponent(itemId)}`, "PATCH", changes)
  } catch (error) {
    return problem(error)
  }
  refresh(projectId, paperId)
  return { error: null }
}

export async function removeItem(
  projectId: string,
  paperId: string,
  itemId: string
): Promise<ItemResult> {
  try {
    await apiJson(`/items/${encodeURIComponent(itemId)}`, "DELETE")
  } catch (error) {
    return problem(error)
  }
  refresh(projectId, paperId)
  return { error: null }
}
