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
    throw new ApiError(response.status, body?.detail ?? "Something went wrong.")
  }
  return response
}
