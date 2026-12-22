import type { Metadata } from "next"

import { PageContainer } from "@/components/layout/page-container"
import { ProjectTabs } from "@/components/layout/project-tabs"
import { ProjectMenu } from "@/components/projects/project-menu"
import { NotFoundState } from "@/components/states/not-found-state"
import { ApiError, redirectIfSignedOut } from "@/lib/api"
import { getProject, type Project } from "@/lib/projects"

type Props = {
  children: React.ReactNode
  params: Promise<{ projectId: string }>
}

// Returns null when the project doesn't exist or isn't yours (404), or the
// address isn't even a valid id (422). Any other error goes to error.tsx.
async function loadProject(projectId: string): Promise<Project | null> {
  try {
    return await getProject(projectId)
  } catch (error) {
    redirectIfSignedOut(error)
    if (
      error instanceof ApiError &&
      (error.status === 404 || error.status === 422)
    ) {
      return null
    }
    throw error
  }
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const project = await loadProject((await params).projectId)
  if (!project) {
    // A template without %s also replaces the titles of the tab pages.
    const title = "Page not found | ResearchGraph"
    return { title: { absolute: title, template: title } }
  }
  return {
    title: {
      default: project.name,
      template: `%s · ${project.name} | ResearchGraph`,
    },
  }
}

export default async function ProjectLayout({ children, params }: Props) {
  const project = await loadProject((await params).projectId)

  // We draw the message here instead of calling notFound(). In Next.js 16,
  // notFound() sends an empty page and draws the 404 in the browser, so dark
  // mode users see a white flash. The cost: status 200 instead of 404, which
  // doesn't matter for private, signed-in pages. See docs/DECISIONS.md.
  if (!project) return <NotFoundState />

  return (
    <PageContainer
      title={project.name}
      actions={<ProjectMenu project={project} />}
    >
      <ProjectTabs projectId={project.id} />
      {children}
    </PageContainer>
  )
}
