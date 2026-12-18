import { Skeleton } from "@/components/ui/skeleton"

type LoadingStateProps = {
  /** Read aloud by screen readers, for example "Loading papers". */
  label: string
  /** How many placeholder rows to show. */
  rows?: number
}

export function LoadingState({ label, rows = 4 }: LoadingStateProps) {
  return (
    <div role="status" className="flex flex-col gap-4">
      <span className="sr-only">{label}</span>
      {Array.from({ length: rows }, (_, row) => (
        <div key={row} className="flex flex-col gap-2" aria-hidden>
          <Skeleton className="h-5 w-2/3 motion-reduce:animate-none" />
          <Skeleton className="h-4 w-1/3 motion-reduce:animate-none" />
        </div>
      ))}
    </div>
  )
}
