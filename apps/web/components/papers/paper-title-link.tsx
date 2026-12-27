import Link from "next/link"
import { ExternalLink } from "lucide-react"

import { paperUrl } from "@/lib/paper-format"

/**
 * The paper's title, linking to its page at the publisher, arXiv or OpenAlex.
 * With `href`, the title opens that page here, and a small icon opens the paper's
 * page elsewhere.
 */
export function PaperTitleLink({
  paper,
  className,
  href,
}: {
  paper: {
    title: string
    doi: string | null
    arxiv_id: string | null
    openalex_id: string | null
  }
  className?: string
  href?: string
}) {
  const url = paperUrl(paper)
  if (href)
    return (
      <span className={className}>
        <Link href={href} className="underline-offset-4 hover:underline">
          {paper.title}
        </Link>
        {url && (
          <a
            href={url}
            target="_blank"
            rel="noreferrer"
            className="ml-1 inline-block text-muted-foreground hover:text-foreground"
          >
            <ExternalLink
              aria-hidden
              className="inline size-3.5 align-baseline"
            />
            <span className="sr-only">Open the paper’s own page (new tab)</span>
          </a>
        )}
      </span>
    )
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
