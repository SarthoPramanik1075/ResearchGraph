import { notFound } from "next/navigation"

import { PageContainer } from "@/components/layout/page-container"
import { ProjectTabs } from "@/components/layout/project-tabs"

export default async function ProjectLayout({
  children,
  params,
}: {
  children: React.ReactNode
  params: Promise<{ projectId: string }>
}) {
  const { projectId } = await params

  // No projects exist until Phase 1 adds the database. Until then the only
  // valid id is "preview", and only while developing (see /dev/shell).
  const isPreview =
    process.env.NODE_ENV !== "production" && projectId === "preview"
  if (!isPreview) notFound()

  return (
    <PageContainer title="Layout preview">
      <ProjectTabs projectId={projectId} />
      {children}
    </PageContainer>
  )
}
