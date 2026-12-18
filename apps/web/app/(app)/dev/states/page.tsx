import type { Metadata } from "next"
import { notFound } from "next/navigation"
import { FileText } from "lucide-react"

import { PageContainer } from "@/components/layout/page-container"
import { EmptyState } from "@/components/states/empty-state"
import { LoadingState } from "@/components/states/loading-state"
import { Button } from "@/components/ui/button"

import { CrashDemo, ErrorDemo } from "./demos"

export const metadata: Metadata = { title: "States check" }

function Example({
  name,
  children,
}: {
  name: string
  children: React.ReactNode
}) {
  return (
    <section aria-label={name} className="flex flex-col gap-3">
      <p className="text-sm font-medium text-muted-foreground">{name}</p>
      <div className="flex flex-col rounded-lg border p-6">{children}</div>
    </section>
  )
}

// Development only: shows the shared states next to each other.
export default function StatesCheckPage() {
  if (process.env.NODE_ENV === "production") notFound()

  return (
    <PageContainer title="States check">
      <Example name="Loading">
        <LoadingState label="Loading example" rows={3} />
      </Example>
      <Example name="Empty">
        <EmptyState
          icon={FileText}
          title="Nothing here yet"
          description="An empty state says what to do next and offers a button."
          action={<Button disabled>Example action</Button>}
        />
      </Example>
      <Example name="Error">
        <ErrorDemo />
      </Example>
      <Example name="Page crash">
        <CrashDemo />
      </Example>
    </PageContainer>
  )
}
