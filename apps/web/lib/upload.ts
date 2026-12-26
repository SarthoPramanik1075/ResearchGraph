"use client"

import { createClient } from "@/lib/supabase/client"
import { isStarting, WAKE_LIMIT_MS, waitUntilAwake } from "@/lib/wake"

// Files go from the browser straight to the API, because the website's host
// (Vercel) refuses requests over 4.5 MB. The API checks everything again.
const MAX_PDF_BYTES = 20 * 1024 * 1024

const SESSION_ENDED = "Your session has ended. Please sign in again."

export class UploadError extends Error {}

/** Sends a PDF to an API path and returns its JSON answer. */
export async function uploadPdf<T>(path: string, file: File): Promise<T> {
  if (
    !file.name.toLowerCase().endsWith(".pdf") &&
    file.type !== "application/pdf"
  )
    throw new UploadError("This file isn't a PDF.")
  if (file.size > MAX_PDF_BYTES)
    throw new UploadError("This PDF is over 20 MB.")

  const { data } = await createClient().auth.getSession()
  const token = data.session?.access_token
  // The next page you open sends you to the login page; here we just say so.
  if (!token) throw new UploadError(SESSION_ENDED)

  const baseUrl = process.env.NEXT_PUBLIC_API_URL ?? ""
  const send = () =>
    fetch(`${baseUrl}${path}`, {
      method: "POST",
      body: file,
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/pdf",
        // Headers can't hold every character, so the name is URL-encoded.
        "X-File-Name": encodeURIComponent(file.name),
      },
    })

  let response: Response | null = null
  try {
    response = await send()
  } catch {
    // No answer: usually the free server is asleep. Handled below.
  }
  // While it starts, the request never reaches the API, so sending it again is safe.
  if (!response || isStarting(response.status)) {
    if (!(await waitUntilAwake(baseUrl, Date.now() + WAKE_LIMIT_MS))) {
      throw new UploadError(
        "The server is still starting. Please try again in a minute."
      )
    }
    try {
      response = await send()
    } catch {
      throw new UploadError("The server can't be reached. Please try again.")
    }
  }
  if (response.status === 401) throw new UploadError(SESSION_ENDED)
  if (response.status === 403)
    throw new UploadError("ResearchGraph is invite-only for now.")
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    throw new UploadError(
      typeof body?.detail === "string"
        ? body.detail
        : "The upload didn't work. Please try again."
    )
  }
  return body as T
}
