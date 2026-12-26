// The free API server (Render) sleeps after 15 minutes without visitors. While it
// starts again, Render either answers 502 or 503 at once, or holds the request
// until the API is up. Waking took over 50 seconds on 2026-12-27, so we allow 100. These helpers wait for it, so a first visit is slow
// rather than broken. Used by both server and browser code: no imports here.

/** How long we wait for the API to wake before giving up. */
export const WAKE_LIMIT_MS = 100_000

/** Once the API is awake, how long one request may take. */
export const REQUEST_LIMIT_MS = 40_000

/** Render's answers while the API is still starting. */
export function isStarting(status: number) {
  return status === 502 || status === 503
}

const pause = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

/**
 * Asks the API's health check until it answers, or until `deadline` (a time in
 * milliseconds). Returns whether the API is awake.
 */
export async function waitUntilAwake(baseUrl: string, deadline: number) {
  while (Date.now() < deadline) {
    try {
      const response = await fetch(`${baseUrl}/health`, {
        cache: "no-store",
        signal: AbortSignal.timeout(Math.max(1_000, deadline - Date.now())),
      })
      if (response.ok) return true
    } catch {
      // Not up yet, or the network dropped: ask again below.
    }
    await pause(2_000)
  }
  return false
}
