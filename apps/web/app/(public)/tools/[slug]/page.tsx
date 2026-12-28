import type { Metadata } from "next"
import Link from "next/link"
import { notFound } from "next/navigation"
import { ArrowLeft, ArrowUpRight, Check } from "lucide-react"

import { ToolBadges } from "@/components/tools/tool-badges"
import { Button } from "@/components/ui/button"
import { CATEGORIES, getTool, TOOLS } from "@/lib/tools"

type Props = { params: Promise<{ slug: string }> }

// Every tool page is built ahead of time; an unknown name is a 404.
export const dynamicParams = false

export function generateStaticParams() {
  return TOOLS.map((tool) => ({ slug: tool.slug }))
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const tool = getTool((await params).slug)
  return tool ? { title: tool.name, description: tool.summary } : {}
}

export default async function ToolPage({ params }: Props) {
  const tool = getTool((await params).slug)
  if (!tool) notFound()
  const category = CATEGORIES.find((c) => c.id === tool.category)!
  const alternatives = tool.alternatives
    .map(getTool)
    .filter((t) => t !== undefined)
  const checked = new Date(`${tool.checked}T00:00:00Z`).toLocaleDateString(
    "en-GB",
    { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }
  )

  return (
    <article className="mx-auto flex max-w-3xl flex-col gap-8 px-6 py-10">
      <Link
        href="/tools"
        className="inline-flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft aria-hidden className="size-4" />
        All tools
      </Link>

      <header className="flex flex-col gap-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex flex-col gap-1">
            <span className="text-sm text-muted-foreground">
              {category.label}
            </span>
            <h1 className="text-3xl font-semibold tracking-tight">
              {tool.name}
            </h1>
          </div>
          <Button asChild>
            <a href={tool.url} target="_blank" rel="noopener noreferrer">
              Visit official site
              <ArrowUpRight aria-hidden />
              <span className="sr-only">(opens in a new tab)</span>
            </a>
          </Button>
        </div>
        <ToolBadges tool={tool} />
        <p className="text-sm text-muted-foreground">
          Last checked on the official site:{" "}
          <time dateTime={tool.checked}>{checked}</time>
        </p>
      </header>

      <Section title="What it's for">
        <p>{tool.purpose}</p>
      </Section>

      <Section title="Features">
        <ul className="flex flex-col gap-2">
          {tool.features.map((feature) => (
            <li key={feature} className="flex gap-2">
              <Check
                aria-hidden
                className="mt-1 size-4 shrink-0 text-primary"
              />
              {feature}
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Pricing">
        <p>{tool.pricing}</p>
      </Section>

      {(tool.ai || tool.openSource || (tool.notes?.length ?? 0) > 0) && (
        <Section title="Good to know">
          <ul className="flex list-disc flex-col gap-1 pl-5">
            {tool.ai && <li>AI features: {tool.ai}.</li>}
            {tool.openSource && (
              <li>
                Open source{tool.openSourceNote && `: ${tool.openSourceNote}`}.
              </li>
            )}
            {tool.notes?.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </Section>
      )}

      {alternatives.length > 0 && (
        <Section title="Alternatives">
          <ul className="grid gap-3 sm:grid-cols-3">
            {alternatives.map((alt) => (
              <li key={alt.slug}>
                <Link
                  href={`/tools/${alt.slug}`}
                  className="flex h-full flex-col gap-1 rounded-lg border p-3 transition-colors hover:bg-accent/40"
                >
                  <span className="font-medium">{alt.name}</span>
                  <span className="text-sm text-muted-foreground">
                    {alt.summary}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </Section>
      )}

      <p className="rounded-lg bg-muted p-4 text-sm text-muted-foreground">
        Facts change. Check the official site before you rely on prices or
        features. ResearchGraph isn&apos;t connected to this tool.
      </p>
    </article>
  )
}

function Section({
  title,
  children,
}: {
  title: string
  children: React.ReactNode
}) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-lg font-semibold">{title}</h2>
      {children}
    </section>
  )
}
