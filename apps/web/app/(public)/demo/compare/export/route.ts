import { ApiError } from "@/lib/api"
import { getDemoFile } from "@/lib/demo"

export const maxDuration = 150

// GET /demo/compare/export?format=csv|md&papers=…: the demo's table as a file.
export async function GET(request: Request) {
  const url = new URL(request.url)
  const format = url.searchParams.get("format") === "md" ? "md" : "csv"
  try {
    const response = await getDemoFile(format, url.searchParams.get("papers"))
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
    if (error instanceof ApiError)
      return new Response(error.message, {
        status: error.status === 0 ? 502 : error.status,
        headers: { "Content-Type": "text/plain; charset=utf-8" },
      })
    throw error
  }
}
