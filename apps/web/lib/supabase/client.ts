import { createBrowserClient } from "@supabase/ssr"

// For code that runs in the browser. Only sign-in and sign-out use Supabase
// directly; all data goes through our API. PDF uploads read the login token
// from here, to send files straight to the API (see lib/upload.ts).
export function createClient() {
  return createBrowserClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!
  )
}
