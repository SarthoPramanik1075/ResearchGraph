"use client"

import Form from "next/form"
import { CircleUser, Search } from "lucide-react"

import { SignOutItem } from "@/components/auth/sign-out-item"
import { ThemeToggle } from "@/components/theme-toggle"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { SidebarTrigger, useSidebar } from "@/components/ui/sidebar"
import { cn } from "@/lib/utils"

export function TopBar({ email }: { email: string }) {
  const { state } = useSidebar()

  return (
    <header className="sticky top-0 z-10 flex h-14 shrink-0 items-center gap-2 border-b bg-background px-4">
      {/* Also shown on wide screens once the sidebar is hidden (Ctrl/Cmd+B),
          so there is always a visible way to bring it back. */}
      <SidebarTrigger className={cn(state === "expanded" && "lg:hidden")} />
      <Form action="/search" role="search" className="relative w-full max-w-md">
        <Search
          className="absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
          aria-hidden
        />
        <Input
          name="q"
          type="search"
          required
          maxLength={300}
          aria-label="Search papers"
          placeholder="Search papers"
          className="pl-8"
        />
      </Form>
      <div className="ml-auto flex items-center gap-1">
        <ThemeToggle />
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon" aria-label="User menu">
              <CircleUser />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-auto">
            <DropdownMenuLabel className="font-normal text-muted-foreground">
              {email}
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <SignOutItem />
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  )
}
