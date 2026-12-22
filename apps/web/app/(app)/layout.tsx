import { redirect } from "next/navigation"

import { AppSidebar } from "@/components/layout/app-sidebar"
import { TopBar } from "@/components/layout/top-bar"
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar"
import { TooltipProvider } from "@/components/ui/tooltip"
import { createClient } from "@/lib/supabase/server"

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

  return (
    <TooltipProvider>
      <SidebarProvider>
        <AppSidebar />
        <SidebarInset className="min-w-0">
          <TopBar email={email} />
          {children}
        </SidebarInset>
      </SidebarProvider>
    </TooltipProvider>
  )
}
