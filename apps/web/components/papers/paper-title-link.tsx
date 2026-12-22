import { ExternalLink } from "lucide-react"

import { paperUrl } from "@/lib/paper-format"

/** The paper's title, linking to its page at the publisher, arXiv or OpenAlex. */
export function PaperTitleLink({
  paper,
  className,
}: {
  paper: {
    title: string
    doi: string | null
    arxiv_id: string | null
    openalex_id: string | null
  }
  className?: string
}) {
  const url = paperUrl(paper)
  // A paper known only from its PDF or a BibTeX entry without IDs has no page.
  if (!url) return <span className={className}>{paper.title}</span>
  return (
    <a
      href={url}
      target="_blank"
      rel="noreferrer"
      className={`group underline-offset-4 hover:underline ${className ?? ""}`}
    >
      {paper.title}
      <ExternalLink
        aria-hidden
        className="ml-1 inline size-3.5 align-baseline text-muted-foreground group-hover:text-foreground"
      />
      <span className="sr-only"> (opens in a new tab)</span>
    </a>
  )
}
