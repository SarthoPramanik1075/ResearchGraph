"use client"

import { useState } from "react"
import { Plus } from "lucide-react"

import { createProject } from "@/app/(app)/projects/actions"
import { ProjectFormDialog } from "@/components/projects/project-form-dialog"
import { Button } from "@/components/ui/button"
import { SidebarGroupAction } from "@/components/ui/sidebar"

const dialogText = {
  title: "New project",
  description:
    "A project holds the papers and notes for one literature review.",
  submitLabel: "Create project",
}

export function NewProjectButton({
  inSidebar = false,
}: {
  inSidebar?: boolean
}) {
  const [open, setOpen] = useState(false)

  return (
    <>
      {inSidebar ? (
        <SidebarGroupAction
          aria-label="New project"
          title="New project"
          onClick={() => setOpen(true)}
        >
          <Plus />
        </SidebarGroupAction>
      ) : (
        <Button onClick={() => setOpen(true)}>
          <Plus aria-hidden /> New project
        </Button>
      )}
      <ProjectFormDialog
        open={open}
        onOpenChange={setOpen}
        action={createProject}
        {...dialogText}
      />
    </>
  )
}
