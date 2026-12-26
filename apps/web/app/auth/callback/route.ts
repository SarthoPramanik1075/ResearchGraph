import { NextResponse, type NextRequest } from "next/server"

import { ApiError, apiFetch } from "@/lib/api"
import { safeNext } from "@/lib/safe-next"
import { createClient } from "@/lib/supabase/server"

// The free API server can take up to a minute to wake; see lib/wake.ts.
export const maxDuration = 60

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
  const { error } = await supabase.auth.exchangeCodeForSession(
    code,
    flowId ? { flowId } : undefined
  )
  if (error) return goTo("/login?error=sign-in-failed")

  // Ask our API whether this person is invited, before showing any page.
  try {
    await apiFetch("/me")
  } catch (error) {
    await supabase.auth.signOut()
    const reason =
      error instanceof ApiError && error.status === 403
        ? "not-invited"
        : "unavailable"
    return goTo(`/login?error=${reason}`)
  }
  return goTo(safeNext(params.get("next")))
}
