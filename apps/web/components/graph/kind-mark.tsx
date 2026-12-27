import { cn } from "@/lib/utils"
import type { NodeKind } from "@/lib/paper-format"

// The same colours and shapes as the graph (see KIND_STYLE in graph-canvas.tsx).
const MARK: Record<NodeKind, string> = {
  paper: "rounded-[3px] bg-[#4f46e5] dark:bg-[#818cf8]",
  model: "rounded-full bg-[#0891b2] dark:bg-[#22d3ee]",
  dataset:
    "bg-[#059669] [clip-path:polygon(25%_5%,75%_5%,100%_50%,75%_95%,25%_95%,0_50%)] dark:bg-[#34d399]",
  metric: "scale-[0.8] rotate-45 rounded-[2px] bg-[#c026d3] dark:bg-[#e879f9]",
}

/** A small shape in the node type's colour, as drawn in the graph. */
export function KindMark({
  kind,
  className,
}: {
  kind: NodeKind
  className?: string
}) {
  return (
    <span
      aria-hidden
      className={cn("inline-block size-3 shrink-0", MARK[kind], className)}
    />
  )
}
