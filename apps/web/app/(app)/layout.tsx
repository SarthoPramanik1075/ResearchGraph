import { redirect } from "next/navigation"
import { Suspense } from "react"

import { AppSidebar } from "@/components/layout/app-sidebar"
import {
  SidebarProjects,
  SidebarProjectsSkeleton,
} from "@/components/layout/sidebar-projects"
import { TopBar } from "@/components/layout/top-bar"
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar"
import { TooltipProvider } from "@/components/ui/tooltip"
import { redirectIfSignedOut } from "@/lib/api"
import { getProjects } from "@/lib/projects"
import { createClient } from "@/lib/supabase/server"

// The free API server can take over a minute to wake; see lib/wake.ts.
// Waking (up to 100 s) plus one request (up to 40 s). Vercel's free plan allows 300.
export const maxDuration = 150

// The (app) folder groups pages that share this layout. Its name is not part
// of the URL: app/(app)/tools/page.tsx is served at /tools.
export default async function AppLayout({
  children,
}: {
  children: React.ReactNode
}) {
  // proxy.ts already sends signed-out visitors to /login. This is a second check.
  const supabase = await createClient()
  const { data } = await supabase.auth.getClaims()
  if (!data?.claims) redirect("/login")
  const email = typeof data.claims.email === "string" ? data.claims.email : ""

  // The project list is not awaited here: a layout that waits for data blocks the
  // whole page, so a sleeping API meant a blank screen. It streams in on its own.
  return (
    <TooltipProvider>
      <SidebarProvider>
        <AppSidebar
          projectList={
            <Suspense fallback={<SidebarProjectsSkeleton />}>
              <ProjectList />
            </Suspense>
          }
        />
        <SidebarInset className="min-w-0">
          <TopBar email={email} />
          {children}
        </SidebarInset>
      </SidebarProvider>
    </TooltipProvider>
  )
}

async function ProjectList() {
  // If the list fails, the sidebar says so, and the page shows its own error.
  let projects = null
  try {
    projects = await getProjects()
  } catch (error) {
    redirectIfSignedOut(error)
  }
  return <SidebarProjects projects={projects} />
}
