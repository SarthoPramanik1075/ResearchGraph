import { redirect } from "next/navigation"

import { ApiError, apiFetch } from "@/lib/api"

// The free API server can take over a minute to wake; see lib/wake.ts.
export const maxDuration = 150

// GET /projects/<id>/compare/export?format=csv|md&papers=…: downloads the table.
// The API makes the file; this passes it on with the API's file name.
export async function GET(
  request: Request,
  { params }: { params: Promise<{ projectId: string }> }
) {
  const { projectId } = await params
  const url = new URL(request.url)
  const format = url.searchParams.get("format") === "md" ? "md" : "csv"
  const papers = url.searchParams.get("papers")
  const query = papers ? `?${new URLSearchParams({ papers })}` : ""
  try {
    const response = await apiFetch(
      `/projects/${encodeURIComponent(projectId)}/compare.${format}${query}`
    )
    return new Response(response.body, {
      headers: {
        "Content-Type":
          response.headers.get("Content-Type") ?? "text/plain; charset=utf-8",
        "Content-Disposition":
          response.headers.get("Content-Disposition") ??
          `attachment; filename="comparison.${format}"`,
      },
    })
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.status === 401) redirect("/auth/signout?reason=expired")
      if (error.status === 403) redirect("/auth/signout?reason=not-invited")
      return new Response(error.message, {
        status: error.status === 0 ? 502 : error.status,
        headers: { "Content-Type": "text/plain; charset=utf-8" },
      })
    }
    throw error
  }
}
