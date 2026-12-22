"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import { FolderOpen, Settings, Wrench } from "lucide-react"

import { NewProjectButton } from "@/components/projects/new-project-button"

import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from "@/components/ui/sidebar"

const footerLinks = [
  { href: "/tools", label: "Tools Directory", icon: Wrench },
  { href: "/settings", label: "Settings", icon: Settings },
]

type SidebarProject = { id: string; name: string }

/** projects is null when the list couldn't be loaded. */
export function AppSidebar({
  projects,
}: {
  projects: SidebarProject[] | null
}) {
  const pathname = usePathname()
  const { setOpenMobile } = useSidebar()
  // On small screens the sidebar covers the page, so close it after a click.
  const closeOnSmallScreens = () => setOpenMobile(false)

  return (
    <Sidebar>
      <SidebarHeader className="h-14 justify-center px-4">
        <Link
          href="/projects"
          onClick={closeOnSmallScreens}
          className="font-heading text-lg font-semibold"
        >
          ResearchGraph
        </Link>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel>Projects</SidebarGroupLabel>
          <NewProjectButton inSidebar />
          <SidebarGroupContent>
            <SidebarMenu>
              <SidebarMenuItem>
                <SidebarMenuButton asChild isActive={pathname === "/projects"}>
                  <Link
                    href="/projects"
                    onClick={closeOnSmallScreens}
                    aria-current={pathname === "/projects" ? "page" : undefined}
                  >
                    <FolderOpen />
                    All projects
                  </Link>
                </SidebarMenuButton>
              </SidebarMenuItem>
              {projects?.map(({ id, name }) => {
                const href = `/projects/${id}/papers`
                const isActive = pathname.startsWith(`/projects/${id}/`)
                return (
                  <SidebarMenuItem key={id}>
                    <SidebarMenuButton asChild isActive={isActive}>
                      <Link
                        href={href}
                        onClick={closeOnSmallScreens}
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
            {projects === null && (
              <p className="px-2 py-2 text-sm text-muted-foreground">
                Projects didn&apos;t load. Reload the page to try again.
              </p>
            )}
            {projects?.length === 0 && (
              <p className="px-2 py-2 text-sm text-muted-foreground">
                No projects yet
              </p>
            )}
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter>
        <SidebarMenu>
          {footerLinks.map(({ href, label, icon: Icon }) => (
            <SidebarMenuItem key={href}>
              <SidebarMenuButton asChild isActive={pathname === href}>
                <Link
                  href={href}
                  onClick={closeOnSmallScreens}
                  aria-current={pathname === href ? "page" : undefined}
                >
                  <Icon />
                  {label}
                </Link>
              </SidebarMenuButton>
            </SidebarMenuItem>
          ))}
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  )
}
