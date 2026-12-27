import { Skeleton } from "@/components/ui/skeleton"

// Both sides of the paper page while its data loads.
export default function PaperLoading() {
  return (
    <div role="status" className="flex flex-col gap-4">
      <span className="sr-only">Loading paper</span>
      <Skeleton className="h-4 w-20 motion-reduce:animate-none" />
      <Skeleton className="h-7 w-2/3 motion-reduce:animate-none" />
      <Skeleton className="h-4 w-1/2 motion-reduce:animate-none" />
      <div className="grid gap-4 lg:grid-cols-[11fr_9fr]">
        <Skeleton className="h-[32rem] w-full motion-reduce:animate-none" />
        <div className="flex flex-col gap-3">
          {Array.from({ length: 5 }, (_, i) => (
            <Skeleton
              key={i}
              className="h-16 w-full motion-reduce:animate-none"
            />
          ))}
        </div>
      </div>
    </div>
  )
}
