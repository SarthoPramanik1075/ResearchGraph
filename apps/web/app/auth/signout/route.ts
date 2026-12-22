import { NextResponse, type NextRequest } from "next/server"

import { createClient } from "@/lib/supabase/server"

const reasons = new Set(["expired", "not-invited"])

// Used when the API refuses a session that still looks valid in the browser.
export async function GET(request: NextRequest) {
  const supabase = await createClient()
  await supabase.auth.signOut()
  const reason = request.nextUrl.searchParams.get("reason")
  const query = reason && reasons.has(reason) ? `?error=${reason}` : ""
  return NextResponse.redirect(new URL(`/login${query}`, request.url))
}
