"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import { FolderOpen, Plus, Settings, Wrench } from "lucide-react"

import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupAction,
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

export function AppSidebar() {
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
          <SidebarGroupAction
            disabled
            aria-label="New project (coming soon)"
            title="New project (coming soon)"
            className="disabled:opacity-50"
          >
            <Plus />
          </SidebarGroupAction>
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
            <p className="px-2 py-2 text-sm text-muted-foreground">
              No projects yet
            </p>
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
