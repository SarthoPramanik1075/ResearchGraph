import { PauseCircle } from "lucide-react"

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"

/** Shown when papers wait but the computer that reads them is off. */
export function ProcessingBanner() {
  return (
    // role="status": a calm notice, not an urgent interruption.
    <Alert role="status" className="border-warning/40 text-warning">
      <PauseCircle aria-hidden />
      <AlertTitle>
        Processing is paused: the processing computer is offline.
      </AlertTitle>
      <AlertDescription>
        Your papers will be read when it&rsquo;s back. Nothing is lost.
      </AlertDescription>
    </Alert>
  )
}
