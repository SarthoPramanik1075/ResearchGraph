import { CircleAlert } from "lucide-react"

import { Button } from "@/components/ui/button"
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from "@/components/ui/empty"

type ErrorStateProps = {
  /** Say what failed in plain words, for example "Papers didn't load". */
  title: string
  description: string
  onRetry: () => void
  /** Matches this error to the server logs. */
  reference?: string
}

export function ErrorState({
  title,
  description,
  onRetry,
  reference,
}: ErrorStateProps) {
  return (
    <Empty role="alert">
      <EmptyHeader>
        <EmptyMedia variant="icon" className="bg-error/10 text-error">
          <CircleAlert aria-hidden />
        </EmptyMedia>
        <EmptyTitle>
          <h2>{title}</h2>
        </EmptyTitle>
        <EmptyDescription>{description}</EmptyDescription>
      </EmptyHeader>
      <EmptyContent>
        <Button onClick={onRetry}>Try again</Button>
        {reference && (
          <p className="text-muted-foreground">
            Reference: <span className="font-mono">{reference}</span>
          </p>
        )}
      </EmptyContent>
    </Empty>
  )
}
