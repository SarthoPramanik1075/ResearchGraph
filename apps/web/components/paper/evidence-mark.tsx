import { AlertTriangle, BadgeCheck } from "lucide-react"

import type { Item } from "@/lib/paper-format"

/** The page and how sure we are of a value: found, name on page, or unverified. */
export function EvidenceMark({
  item,
}: {
  item: Pick<Item, "page" | "evidence">
}) {
  const page = item.page === null ? "no source" : `p.${item.page}`
  switch (item.evidence) {
    case "verified":
      return (
        <span className="inline-flex items-center gap-0.5 text-xs text-success">
          {page}
          <BadgeCheck aria-label="quote found" className="size-3" />
        </span>
      )
    case "found_in_table":
      return (
        <span
          className="text-xs text-muted-foreground"
          title="The name is printed on this page, usually in a table."
        >
          {page} · name on page
        </span>
      )
    default:
      return (
        <span
          className="inline-flex items-center gap-0.5 text-xs text-warning"
          title="The quote isn't in the PDF. Check this value yourself."
        >
          <AlertTriangle aria-hidden className="size-3" />
          {page} · unverified
        </span>
      )
  }
}
