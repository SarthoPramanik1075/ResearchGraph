import type { Metadata } from "next"
import Link from "next/link"
import { Eye } from "lucide-react"

import { ProjectTabs } from "@/components/layout/project-tabs"
import { ProjectScope } from "@/components/project-scope"
import { EmptyState } from "@/components/states/empty-state"
import { Button } from "@/components/ui/button"
import { ApiError } from "@/lib/api"
import { getDemo, type Demo } from "@/lib/demo"

// The free API server can take over a minute to wake; see lib/wake.ts.
export const maxDuration = 150

export const metadata: Metadata = {
  title: { default: "Demo project", template: "%s · Demo | ResearchGraph" },
  description:
    "A read-only ResearchGraph project: papers, an evidence-linked comparison and a graph.",
}

export default async function DemoLayout({
  children,
}: {
  children: React.ReactNode
}) {
  let demo: Demo
  try {
    demo = await getDemo()
  } catch (error) {
    if (error instanceof ApiError && error.status === 404)
      return (
        <div className="mx-auto max-w-6xl px-6 py-16">
          <EmptyState
            icon={Eye}
            title="The demo isn't ready yet"
            description="A public example project is being prepared. You can sign up and try ResearchGraph with your own papers."
            action={
              <Button asChild>
                <Link href="/login">Sign up free</Link>
              </Button>
            }
          />
        </div>
      )
    throw error // shown by error.tsx, with a "Try again" button
  }

  return (
    <ProjectScope base="/demo" readOnly>
      <div className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-6 py-8">
        <div className="flex flex-wrap items-center gap-3 rounded-lg border bg-muted/50 px-4 py-3 text-sm">
          <Eye aria-hidden className="size-4 text-muted-foreground" />
          <span className="mr-auto">
            <strong className="font-medium">Demo project:</strong> read-only.
            Click any value to see the sentence it came from.
          </span>
          <Button asChild size="sm">
            <Link href="/login">Make your own</Link>
          </Button>
        </div>
        <div className="flex flex-col gap-1">
          <h1 className="text-2xl font-semibold">{demo.project.name}</h1>
          {demo.project.description && (
            <p className="text-muted-foreground">{demo.project.description}</p>
          )}
        </div>
        <ProjectTabs projectId={demo.project.id} />
        {children}
      </div>
    </ProjectScope>
  )
}
