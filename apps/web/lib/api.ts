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
  // so the sign-in callback passes it here. null: a public call, sent without a token.
  sessionToken?: string | null
) {
  let token = sessionToken
  if (token === undefined) {
    const supabase = await createClient()
    // getSession only reads the token here. The API checks its signature itself.
    const { data } = await supabase.auth.getSession()
    token = data.session?.access_token
  }
  if (token === undefined || token === "")
    throw new ApiError(401, "Please sign in.")

  const baseUrl = process.env.API_URL ?? ""
  const started = Date.now()
  const deadline = started + WAKE_LIMIT_MS
  // Written to Vercel's logs when a call fails, so the cause can be found later.
  // Never the token. The method and path only, without query values.
  const where = `${init.method ?? "GET"} ${path.split("?")[0]}`
  const log = (what: string) =>
    console.error(
      `API call failed: ${where}: ${what} after ${Math.round((Date.now() - started) / 1000)} s`
    )
  const send = (limit: number) =>
    fetch(`${baseUrl}${path}`, {
      ...init,
      headers: token
        ? { ...init.headers, Authorization: `Bearer ${token}` }
        : init.headers,
      cache: "no-store",
      signal: AbortSignal.timeout(limit),
    })

  let response: Response | null = null
  try {
    // Render may hold this first request while the API wakes: allow the whole wait.
    response = await send(WAKE_LIMIT_MS)
  } catch (error) {
    // No answer at all: usually the free server is asleep. Handled below.
    log(
      `no answer (${error instanceof Error ? error.name : "error"}), waiting for it to wake`
    )
  }
  if (response && isStarting(response.status))
    log(`answered ${response.status}, waiting for it to wake`)
  // While the free server starts, Render refuses the request before it reaches
  // the API, so sending it again after the API wakes can't do anything twice.
  if (!response || isStarting(response.status)) {
    if (!(await waitUntilAwake(baseUrl, deadline))) {
      log("still not awake, giving up")
      throw new ApiError(
        0,
        "The server is still starting. Please try again in a minute."
      )
    }
    try {
      response = await send(REQUEST_LIMIT_MS)
    } catch (error) {
      log(
        `no answer after waking (${error instanceof Error ? error.name : "error"})`
      )
      throw new ApiError(0, "The server can't be reached right now.")
    }
  }
  if (!response.ok) {
    // 401, 403, 404, 409 and 422 are normal answers (signed out, not found...).
    if (response.status >= 500 || response.status === 429)
      log(`answered ${response.status}`)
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
