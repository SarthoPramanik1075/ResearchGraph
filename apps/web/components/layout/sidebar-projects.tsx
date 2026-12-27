"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"

import {
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSkeleton,
  useSidebar,
} from "@/components/ui/sidebar"

type SidebarProject = { id: string; name: string }

/** projects is null when the list couldn't be loaded. */
export function SidebarProjects({
  projects,
}: {
  projects: SidebarProject[] | null
}) {
  const pathname = usePathname()
  const { setOpenMobile } = useSidebar()

  if (projects === null) {
    return (
      <p className="px-2 py-2 text-sm text-muted-foreground">
        Projects didn&apos;t load. Reload the page to try again.
      </p>
    )
  }
  if (projects.length === 0) {
    return (
      <p className="px-2 py-2 text-sm text-muted-foreground">No projects yet</p>
    )
  }
  return (
    <SidebarMenu>
      {projects.map(({ id, name }) => {
        const isActive = pathname.startsWith(`/projects/${id}/`)
        return (
          <SidebarMenuItem key={id}>
            <SidebarMenuButton asChild isActive={isActive}>
              <Link
                href={`/projects/${id}/papers`}
                // On small screens the sidebar covers the page, so close it.
                onClick={() => setOpenMobile(false)}
                aria-current={isActive ? "page" : undefined}
                className="pl-8"
              >
                <span className="truncate">{name}</span>
              </Link>
            </SidebarMenuButton>
          </SidebarMenuItem>
        )
      })}
    </SidebarMenu>
  )
}

/** Shown while the list loads; the free API may take a minute to wake. */
export function SidebarProjectsSkeleton() {
  return (
    <SidebarMenu role="status">
      <span className="sr-only">Loading projects</span>
      {Array.from({ length: 3 }, (_, index) => (
        <SidebarMenuItem key={index} className="pl-6">
          <SidebarMenuSkeleton />
        </SidebarMenuItem>
      ))}
    </SidebarMenu>
  )
}
