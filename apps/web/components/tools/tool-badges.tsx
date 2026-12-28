import { Code2, Sparkles } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { PRICE_LABEL, type Tool } from "@/lib/tools"

export function ToolBadges({ tool }: { tool: Tool }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      <Badge
        variant={tool.price === "not_stated" ? "outline" : "secondary"}
        className="font-normal"
      >
        {PRICE_LABEL[tool.price]}
      </Badge>
      {tool.ai && (
        <Badge variant="outline" className="gap-1 font-normal">
          <Sparkles aria-hidden className="size-3" />
          AI-powered
        </Badge>
      )}
      {tool.openSource && (
        <Badge variant="outline" className="gap-1 font-normal">
          <Code2 aria-hidden className="size-3" />
          Open source
        </Badge>
      )}
    </div>
  )
}
