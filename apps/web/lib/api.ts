import { redirect } from "next/navigation"

import { createClient } from "@/lib/supabase/server"
import {
  isStarting,
  REQUEST_LIMIT_MS,
  WAKE_LIMIT_MS,
  waitUntilAwake,
} from "@/lib/wake"

// Calls our API from the server, as the signed-in user. Never import this in
// browser code: API_URL and the token stay on the server.

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string
  ) {
    super(message)
  }
}

/** Status 0 means the API could not be reached at all. */
export async function apiFetch(
  path: string,
  init: RequestInit = {},
  // Right after sign-in, the new token isn't in the request's cookies yet,
  // so the sign-in callback passes it here.
  sessionToken?: string
) {
  let token = sessionToken
  if (!token) {
    const supabase = await createClient()
    // getSession only reads the token here. The API checks its signature itself.
    const { data } = await supabase.auth.getSession()
    token = data.session?.access_token
  }
  if (!token) throw new ApiError(401, "Please sign in.")

  const baseUrl = process.env.API_URL ?? ""
  const deadline = Date.now() + WAKE_LIMIT_MS
  const send = (limit: number) =>
    fetch(`${baseUrl}${path}`, {
      ...init,
      headers: { ...init.headers, Authorization: `Bearer ${token}` },
      cache: "no-store",
      signal: AbortSignal.timeout(limit),
    })

  let response: Response | null = null
  try {
    // Render may hold this first request while the API wakes: allow the whole wait.
    response = await send(WAKE_LIMIT_MS)
  } catch {
    // No answer at all: usually the free server is asleep. Handled below.
  }
  // While the free server starts, Render refuses the request before it reaches
  // the API, so sending it again after the API wakes can't do anything twice.
  if (!response || isStarting(response.status)) {
    if (!(await waitUntilAwake(baseUrl, deadline))) {
      throw new ApiError(
        0,
        "The server is still starting. Please try again in a minute."
      )
    }
    try {
      response = await send(REQUEST_LIMIT_MS)
    } catch {
      throw new ApiError(0, "The server can't be reached right now.")
    }
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const detail = body?.detail
    // Validation errors come as a list; the website checks input before sending,
    // so a short message is enough.
    throw new ApiError(
      response.status,
      typeof detail === "string" ? detail : "Something went wrong."
    )
  }
  return response
}

/** Sends JSON and returns the JSON answer (or nothing, for "204 No Content"). */
export async function apiJson<T>(
  path: string,
  method = "GET",
  body?: unknown
): Promise<T> {
  const response = await apiFetch(path, {
    method,
    ...(body === undefined
      ? {}
      : {
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }),
  })
  return (response.status === 204 ? undefined : await response.json()) as T
}

/**
 * If the session expired or the person is no longer invited, signs them out
 * and shows the reason on the sign-in page. Other errors are left to the caller.
 */
export function redirectIfSignedOut(error: unknown) {
  if (error instanceof ApiError && error.status === 401) {
    redirect("/auth/signout?reason=expired")
  }
  if (error instanceof ApiError && error.status === 403) {
    redirect("/auth/signout?reason=not-invited")
  }
}
