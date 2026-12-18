import type { Metadata } from "next"
import { FolderOpen } from "lucide-react"

import { PageContainer } from "@/components/layout/page-container"
import { EmptyState } from "@/components/states/empty-state"
import { Button } from "@/components/ui/button"

export const metadata: Metadata = { title: "Projects" }

export default function ProjectsPage() {
  return (
    <PageContainer title="Projects">
      <EmptyState
        icon={FolderOpen}
        title="No projects yet"
        description="A project will hold the papers, comparisons and notes for one literature review."
        action={<Button disabled>New project (coming soon)</Button>}
      />
    </PageContainer>
  )
}
