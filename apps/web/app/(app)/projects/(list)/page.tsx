import type { Metadata } from "next"
import Link from "next/link"
import { FolderOpen } from "lucide-react"

import { PageContainer } from "@/components/layout/page-container"
import { NewProjectButton } from "@/components/projects/new-project-button"
import { ProjectMenu } from "@/components/projects/project-menu"
import { EmptyState } from "@/components/states/empty-state"
import {
  Card,
  CardAction,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { redirectIfSignedOut } from "@/lib/api"
import { getProjects, type Project } from "@/lib/projects"

export const metadata: Metadata = { title: "Projects" }

export default async function ProjectsPage() {
  let projects: Project[]
  try {
    projects = await getProjects()
  } catch (error) {
    redirectIfSignedOut(error)
    throw error // shown by error.tsx, with a "Try again" button
  }

  if (projects.length === 0) {
    return (
      <PageContainer title="Projects">
        <EmptyState
          icon={FolderOpen}
          title="No projects yet"
          description="A project holds the papers, comparisons and notes for one literature review."
          action={<NewProjectButton />}
        />
      </PageContainer>
    )
  }

  return (
    <PageContainer title="Projects">
      <div className="flex justify-end">
        <NewProjectButton />
      </div>
      <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {projects.map((project) => (
          <li key={project.id}>
            <ProjectCard project={project} />
          </li>
        ))}
      </ul>
    </PageContainer>
  )
}

function ProjectCard({ project }: { project: Project }) {
  const papers =
    project.paper_count === 1 ? "1 paper" : `${project.paper_count} papers`
  const updated = new Date(project.updated_at).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  })

  return (
    <Card className="relative h-full transition-colors hover:bg-muted/40">
      <CardHeader>
        <CardTitle>
          <h2 className="text-lg">
            {/* The link covers the whole card, except the menu button. */}
            <Link
              href={`/projects/${project.id}/papers`}
              className="outline-none after:absolute after:inset-0 after:rounded-xl focus-visible:after:ring-3 focus-visible:after:ring-ring/50"
            >
              {project.name}
            </Link>
          </h2>
        </CardTitle>
        {project.description && (
          <CardDescription className="line-clamp-2">
            {project.description}
          </CardDescription>
        )}
        <CardAction className="relative z-10">
          <ProjectMenu project={project} />
        </CardAction>
      </CardHeader>
      <CardFooter className="mt-auto text-sm text-muted-foreground">
        {papers} · Updated {updated}
      </CardFooter>
    </Card>
  )
}
