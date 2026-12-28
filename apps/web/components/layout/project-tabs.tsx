"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"

import { useScope } from "@/components/project-scope"
import { cn } from "@/lib/utils"

const tabs = [
  { segment: "papers", label: "Papers" },
  { segment: "compare", label: "Compare" },
  { segment: "graph", label: "Graph" },
  { segment: "notes", label: "Notes" },
]

// These are links rather than shadcn Tabs because each tab has its own URL:
// refresh, the back button and sharing a link all keep the right tab open.
export function ProjectTabs({ projectId }: { projectId: string }) {
  const pathname = usePathname()
  const { base, readOnly } = useScope(projectId)

  return (
    <nav aria-label="Project sections" className="flex gap-1 border-b">
      {tabs
        // The demo has no notes.
        .filter(({ segment }) => !(readOnly && segment === "notes"))
        .map(({ segment, label }) => {
          const href = `${base}/${segment}`
          // A paper's page belongs to the Papers tab.
          const isActive = pathname === href || pathname.startsWith(`${href}/`)
          return (
            <Link
              key={segment}
              href={href}
              aria-current={isActive ? "page" : undefined}
              className={cn(
                "-mb-px rounded-t-md border-b-2 px-3 py-2 text-sm font-medium outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                isActive
                  ? "border-link text-link"
                  : "border-transparent text-muted-foreground hover:text-foreground"
              )}
            >
              {label}
            </Link>
          )
        })}
    </nav>
  )
}
