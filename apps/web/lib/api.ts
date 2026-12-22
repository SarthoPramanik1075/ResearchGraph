import { redirect } from "next/navigation"

import { createClient } from "@/lib/supabase/server"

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
export async function apiFetch(path: string, init: RequestInit = {}) {
  const supabase = await createClient()
  // getSession only reads the token here. The API checks its signature itself.
  const { data } = await supabase.auth.getSession()
  const token = data.session?.access_token
  if (!token) throw new ApiError(401, "Please sign in.")

  let response: Response
  try {
    response = await fetch(`${process.env.API_URL}${path}`, {
      ...init,
      headers: { ...init.headers, Authorization: `Bearer ${token}` },
      cache: "no-store",
      // The free API server sleeps when unused and can take a minute to wake.
      signal: AbortSignal.timeout(90_000),
    })
  } catch {
    throw new ApiError(0, "The server can't be reached right now.")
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
