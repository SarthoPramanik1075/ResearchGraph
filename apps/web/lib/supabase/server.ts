import { createServerClient } from "@supabase/ssr"
import { cookies } from "next/headers"

// For server components, route handlers and server actions. The session is
// kept in cookies, so the server and the browser see the same sign-in.
export async function createClient() {
  const cookieStore = await cookies()
  return createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!,
    {
      cookies: {
        getAll: () => cookieStore.getAll(),
        setAll(cookiesToSet) {
          try {
            for (const { name, value, options } of cookiesToSet) {
              cookieStore.set(name, value, options)
            }
          } catch {
            // Server components can't set cookies. That's fine: proxy.ts
            // refreshes the session before every page.
          }
        },
      },
    }
  )
}
