"use client"

import { createClient } from "@/lib/supabase/client"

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

  let response: Response
  try {
    response = await fetch(`${process.env.NEXT_PUBLIC_API_URL}${path}`, {
      method: "POST",
      body: file,
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/pdf",
        // Headers can't hold every character, so the name is URL-encoded.
        "X-File-Name": encodeURIComponent(file.name),
      },
    })
  } catch {
    throw new UploadError(
      "The server can't be reached. It may be waking up: try again in a minute."
    )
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
