"use client"

import { useState, useTransition } from "react"
import { usePathname } from "next/navigation"
import { MoreVertical, Pencil, Trash2 } from "lucide-react"

import { deleteProject, renameProject } from "@/app/(app)/projects/actions"
import { ProjectFormDialog } from "@/components/projects/project-form-dialog"
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import type { Project } from "@/lib/projects"

export function ProjectMenu({ project }: { project: Project }) {
  const [renaming, setRenaming] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState<string | null>(null)
  const [pending, startTransition] = useTransition()
  const pathname = usePathname()

  function confirmDelete() {
    // On the project's own page, the server sends us to the list afterwards.
    const onProjectPage = pathname.startsWith(`/projects/${project.id}/`)
    startTransition(async () => {
      const { error } = await deleteProject(project.id, onProjectPage)
      if (error) setDeleteError(error)
      else setDeleting(false)
    })
  }

  const papers =
    project.paper_count === 1 ? "1 paper" : `${project.paper_count} papers`

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`Actions for ${project.name}`}
          >
            <MoreVertical />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem onSelect={() => setRenaming(true)}>
            <Pencil aria-hidden /> Rename
          </DropdownMenuItem>
          <DropdownMenuItem
            variant="destructive"
            onSelect={() => {
              setDeleteError(null)
              setDeleting(true)
            }}
          >
            <Trash2 aria-hidden /> Delete
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>

      <ProjectFormDialog
        open={renaming}
        onOpenChange={setRenaming}
        title="Rename project"
        description="Change the name or description."
        submitLabel="Save"
        action={renameProject.bind(null, project.id)}
        initial={{ name: project.name, description: project.description }}
      />

      <AlertDialog open={deleting} onOpenChange={setDeleting}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              Delete &ldquo;{project.name}&rdquo;?
            </AlertDialogTitle>
            <AlertDialogDescription>
              This also deletes its {papers}, their PDFs and all its notes. You
              can&apos;t undo it.
            </AlertDialogDescription>
          </AlertDialogHeader>
          {deleteError && (
            <p role="alert" className="text-sm text-error">
              {deleteError}
            </p>
          )}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={pending}>Cancel</AlertDialogCancel>
            {/* A plain button, so the dialog stays open until deleting finishes. */}
            <Button
              variant="destructive"
              disabled={pending}
              onClick={confirmDelete}
            >
              {pending ? "Deleting..." : "Delete project"}
            </Button>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}
