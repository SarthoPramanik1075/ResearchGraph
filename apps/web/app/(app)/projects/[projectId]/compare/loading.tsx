import { Skeleton } from "@/components/ui/skeleton"

export default function CompareLoading() {
  return (
    <div role="status" className="flex flex-col gap-3">
      <span className="sr-only">Loading the comparison</span>
      <div className="flex gap-2">
        <Skeleton className="h-9 w-48 motion-reduce:animate-none" />
        <Skeleton className="h-9 w-40 motion-reduce:animate-none" />
      </div>
      {Array.from({ length: 5 }, (_, i) => (
        <Skeleton key={i} className="h-14 w-full motion-reduce:animate-none" />
      ))}
    </div>
  )
}
