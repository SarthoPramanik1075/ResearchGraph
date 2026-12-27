import { Skeleton } from "@/components/ui/skeleton"

// Shown while a project's own layout loads its name: without it, a sleeping API
// meant a blank page. Next.js puts this around app/(app)/projects/[projectId]/layout.tsx.
export default function ProjectLoading() {
  return (
    <div
      role="status"
      className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-6 p-6"
    >
      <span className="sr-only">Loading project</span>
      <Skeleton className="h-8 w-64 motion-reduce:animate-none" />
      <Skeleton className="h-9 w-80 motion-reduce:animate-none" />
      <Skeleton className="h-64 w-full motion-reduce:animate-none" />
    </div>
  )
}
