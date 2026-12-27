import { Skeleton } from "@/components/ui/skeleton"

export default function GraphLoading() {
  return (
    <div role="status" className="flex flex-col gap-3">
      <span className="sr-only">Loading the graph</span>
      <div className="flex gap-2">
        {Array.from({ length: 4 }, (_, i) => (
          <Skeleton
            key={i}
            className="h-8 w-24 rounded-full motion-reduce:animate-none"
          />
        ))}
      </div>
      <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <Skeleton className="h-[calc(100svh-14rem)] min-h-[28rem] rounded-xl motion-reduce:animate-none" />
        <Skeleton className="hidden h-[calc(100svh-14rem)] min-h-[28rem] rounded-xl motion-reduce:animate-none lg:block" />
      </div>
    </div>
  )
}
