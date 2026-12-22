import { PageContainer } from "@/components/layout/page-container"
import { Skeleton } from "@/components/ui/skeleton"

export default function ProjectsLoading() {
  return (
    <PageContainer title="Projects">
      <div role="status" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <span className="sr-only">Loading projects</span>
        {Array.from({ length: 3 }, (_, index) => (
          <Skeleton
            key={index}
            className="h-32 rounded-xl motion-reduce:animate-none"
          />
        ))}
      </div>
    </PageContainer>
  )
}
