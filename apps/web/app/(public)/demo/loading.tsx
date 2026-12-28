import { Skeleton } from "@/components/ui/skeleton"

export default function DemoLoading() {
  return (
    <div role="status" className="flex flex-col gap-3">
      <span className="sr-only">Loading the demo</span>
      {Array.from({ length: 5 }, (_, i) => (
        <Skeleton key={i} className="h-14 w-full motion-reduce:animate-none" />
      ))}
    </div>
  )
}
