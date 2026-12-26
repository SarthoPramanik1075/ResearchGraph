import { NextResponse, type NextRequest } from "next/server"

import { ApiError, apiFetch } from "@/lib/api"
import { safeNext } from "@/lib/safe-next"
import { createClient } from "@/lib/supabase/server"

// The free API server can take over a minute to wake; see lib/wake.ts.
// Waking (up to 100 s) plus one request (up to 40 s). Vercel's free plan allows 300.
export const maxDuration = 150

// Google or GitHub sends people here after they agree to sign in, with a
// one-time code that we exchange for a session.
export async function GET(request: NextRequest) {
  const params = request.nextUrl.searchParams
  const code = params.get("code")
  const flowId = params.get("sb_flow_id")
  const goTo = (path: string) =>
    NextResponse.redirect(new URL(path, request.url))

  if (!code) return goTo("/login?error=sign-in-failed")
  const supabase = await createClient()
  const { data, error } = await supabase.auth.exchangeCodeForSession(
    code,
    flowId ? { flowId } : undefined
  )
  if (error || !data.session) {
    console.error("Sign-in: exchanging the code failed:", error?.message)
    return goTo("/login?error=sign-in-failed")
  }

  // Ask our API whether this person is invited, before showing any page.
  // The new token goes along directly: it isn't readable from cookies yet.
  try {
    await apiFetch("/me", {}, data.session.access_token)
  } catch (error) {
    const status = error instanceof ApiError ? error.status : -1
    // Shows in the host's logs; never includes the token.
    console.error(
      `Sign-in: the API check failed with status ${status}:`,
      error instanceof Error ? error.message : error
    )
    await supabase.auth.signOut()
    const reason =
      status === 403
        ? "not-invited"
        : status === 401
          ? "sign-in-failed"
          : "unavailable"
    return goTo(`/login?error=${reason}`)
  }
  return goTo(safeNext(params.get("next")))
}
