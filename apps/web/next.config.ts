import path from "node:path"

import { loadEnvConfig } from "@next/env"
import type { NextConfig } from "next"

// The settings are in one .env file at the repository root, shared with the API.
// On Vercel there is no such file, and the settings come from the dashboard.
// forceReload: Next.js has already read this folder and would otherwise reuse that.
loadEnvConfig(
  path.resolve(process.cwd(), "../.."),
  process.env.NODE_ENV !== "production",
  undefined,
  true
)

const nextConfig: NextConfig = {
  // Built into the code, so every part sees them, including proxy.ts.
  // API_URL is read only by server code, so it never reaches the browser.
  env: {
    NEXT_PUBLIC_SUPABASE_URL: process.env.NEXT_PUBLIC_SUPABASE_URL,
    NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY:
      process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY,
    API_URL: process.env.API_URL,
    // The browser uploads PDFs straight to the API: Vercel refuses requests over 4.5 MB.
    NEXT_PUBLIC_API_URL: process.env.API_URL,
  },
  // BibTeX files up to 1 MB are sent through a server action; the default limit
  // is 1 MB for the whole request, which leaves no room for the form around it.
  experimental: { serverActions: { bodySizeLimit: "2mb" } },
  // Keep the development-only Next.js badge off the sidebar links.
  devIndicators: { position: "bottom-right" },
}

export default nextConfig
