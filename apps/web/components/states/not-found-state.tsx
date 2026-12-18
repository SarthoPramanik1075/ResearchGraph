import Link from "next/link"
import { SearchX } from "lucide-react"

import { EmptyState } from "@/components/states/empty-state"
import { Button } from "@/components/ui/button"

export function NotFoundState() {
  return (
    <EmptyState
      icon={SearchX}
      title="Page not found"
      description="The link may be wrong, or the page may have been removed."
      action={
        <Button asChild>
          <Link href="/projects">Go to projects</Link>
        </Button>
      }
    />
  )
}
