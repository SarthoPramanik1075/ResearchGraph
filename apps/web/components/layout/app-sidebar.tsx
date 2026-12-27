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

/**
 * projectList is drawn by the layout and may arrive later: the free API can take a
 * minute to wake, and the rest of the page shouldn't wait for it.
 */
export function AppSidebar({ projectList }: { projectList: React.ReactNode }) {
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
            </SidebarMenu>
            {projectList}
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
