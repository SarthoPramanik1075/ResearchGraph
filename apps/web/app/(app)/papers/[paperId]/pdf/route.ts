import { redirect } from "next/navigation"

import { ApiError, apiJson } from "@/lib/api"

// The free API server can take over a minute to wake; see lib/wake.ts.
// Waking (up to 100 s) plus one request (up to 40 s). Vercel's free plan allows 300.
export const maxDuration = 150

// GET /papers/<id>/pdf: sends the browser to a private link to the PDF, valid for
// five minutes. The file itself comes from storage, not through this server.
export async function GET(
  _: Request,
  { params }: { params: Promise<{ paperId: string }> }
) {
  const { paperId } = await params
  let url: string
  try {
    ;({ url } = await apiJson<{ url: string }>(
      `/papers/${encodeURIComponent(paperId)}/file`
    ))
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.status === 401) redirect("/auth/signout?reason=expired")
      if (error.status === 403) redirect("/auth/signout?reason=not-invited")
      return new Response(
        error.status === 0
          ? "The server can't be reached right now."
          : error.message,
        {
          status: error.status === 0 ? 502 : error.status,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        }
      )
    }
    throw error
  }
  redirect(url)
}
