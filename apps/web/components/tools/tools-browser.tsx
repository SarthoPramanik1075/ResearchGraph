"use client"

import { useMemo, useState } from "react"
import Link from "next/link"
import { Search, Sparkles, Wallet } from "lucide-react"

import { EmptyState } from "@/components/states/empty-state"
import { ToolBadges } from "@/components/tools/tool-badges"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  CATEGORIES,
  hasFreeOption,
  type CategoryId,
  type Tool,
} from "@/lib/tools"
import { cn } from "@/lib/utils"

const CATEGORY_LABEL = Object.fromEntries(
  CATEGORIES.map((c) => [c.id, c.label])
) as Record<CategoryId, string>

export function ToolsBrowser({ tools }: { tools: Tool[] }) {
  const [query, setQuery] = useState("")
  const [category, setCategory] = useState<CategoryId | null>(null)
  const [freeOnly, setFreeOnly] = useState(false)
  const [aiOnly, setAiOnly] = useState(false)

  const shown = useMemo(() => {
    const words = query.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean)
    return tools.filter((tool) => {
      if (category && tool.category !== category) return false
      if (freeOnly && !hasFreeOption(tool)) return false
      if (aiOnly && !tool.ai) return false
      const text =
        `${tool.name} ${tool.summary} ${tool.purpose} ${CATEGORY_LABEL[tool.category]}`.toLocaleLowerCase()
      return words.every((w) => text.includes(w))
    })
  }, [tools, query, category, freeOnly, aiOnly])

  const clear = () => {
    setQuery("")
    setCategory(null)
    setFreeOnly(false)
    setAiOnly(false)
  }

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative w-full sm:w-72">
          <Search
            aria-hidden
            className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            type="search"
            aria-label="Search tools"
            placeholder="Search tools…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="pl-8"
          />
        </div>
        <Toggle pressed={freeOnly} onClick={() => setFreeOnly(!freeOnly)}>
          <Wallet aria-hidden className="size-4" />
          Free or free plan
        </Toggle>
        <Toggle pressed={aiOnly} onClick={() => setAiOnly(!aiOnly)}>
          <Sparkles aria-hidden className="size-4" />
          AI-powered
        </Toggle>
      </div>

      <div
        role="group"
        aria-label="Category"
        className="flex flex-wrap gap-1.5"
      >
        <Chip pressed={category === null} onClick={() => setCategory(null)}>
          All
        </Chip>
        {CATEGORIES.map((c) => (
          <Chip
            key={c.id}
            pressed={category === c.id}
            onClick={() => setCategory(category === c.id ? null : c.id)}
          >
            {c.label}
          </Chip>
        ))}
      </div>

      <p role="status" className="text-sm text-muted-foreground">
        {shown.length === 1 ? "1 tool" : `${shown.length} tools`}
        {shown.length !== tools.length && ` of ${tools.length}`}
      </p>

      {shown.length === 0 ? (
        <EmptyState
          icon={Search}
          title="No tool matches"
          description="Try fewer words, or another category."
          action={<Button onClick={clear}>Clear filters</Button>}
        />
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {shown.map((tool) => (
            <li key={tool.slug}>
              <Link
                href={`/tools/${tool.slug}`}
                className="group flex h-full flex-col gap-3 rounded-xl border bg-card p-5 transition-colors hover:border-primary/50 hover:bg-accent/40 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
              >
                <div className="flex flex-col gap-0.5">
                  <span className="text-xs text-muted-foreground">
                    {CATEGORY_LABEL[tool.category]}
                  </span>
                  <h2 className="text-lg font-semibold group-hover:underline group-hover:underline-offset-4">
                    {tool.name}
                  </h2>
                </div>
                <p className="flex-1 text-sm text-muted-foreground">
                  {tool.summary}
                </p>
                <ToolBadges tool={tool} />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function Toggle({
  pressed,
  onClick,
  children,
}: {
  pressed: boolean
  onClick: () => void
  children: React.ReactNode
}) {
  return (
    <Button
      variant={pressed ? "default" : "outline"}
      aria-pressed={pressed}
      onClick={onClick}
    >
      {children}
    </Button>
  )
}

function Chip({
  pressed,
  onClick,
  children,
}: {
  pressed: boolean
  onClick: () => void
  children: React.ReactNode
}) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      onClick={onClick}
      className={cn(
        "h-8 rounded-full border px-3 text-sm transition-colors focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
        pressed
          ? "border-primary bg-primary text-primary-foreground"
          : "bg-background hover:bg-accent"
      )}
    >
      {children}
    </button>
  )
}
