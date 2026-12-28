"use client"

import { Suspense, useCallback, useMemo, useState } from "react"
import { useRouter } from "next/navigation"
import { useTheme } from "next-themes"
import { Info, Search } from "lucide-react"

import {
  loadEntity as ownerLoadEntity,
  loadMethod as ownerLoadMethod,
  type Result,
} from "@/app/(app)/projects/[projectId]/graph/actions"
import GraphCanvas from "@/components/graph/graph-canvas"
import { KindMark } from "@/components/graph/kind-mark"
import { MergeDialog } from "@/components/graph/merge-dialog"
import { EntityPanel, PaperPanel } from "@/components/graph/node-panels"
import { useScope } from "@/components/project-scope"
import { Input } from "@/components/ui/input"
import { Skeleton } from "@/components/ui/skeleton"
import {
  NODE_KINDS,
  type EntityDetail,
  type Item,
  type NodeKind,
  type ProjectGraph,
} from "@/lib/paper-format"
import { cn } from "@/lib/utils"

type Loading =
  | { id: string; method: Promise<Result<Item[]>> }
  | { id: string; entity: Promise<Result<EntityDetail>> }

/** How the side panels read details: the owner's routes, or the demo's. */
export type GraphLoaders = {
  loadEntity: (
    projectId: string,
    entityId: string
  ) => Promise<Result<EntityDetail>>
  loadMethod: (paperId: string) => Promise<Result<Item[]>>
}

const OWNER_LOADERS: GraphLoaders = {
  loadEntity: ownerLoadEntity,
  loadMethod: ownerLoadMethod,
}

export function GraphView({
  projectId,
  graph,
  loaders = OWNER_LOADERS,
}: {
  projectId: string
  graph: ProjectGraph
  loaders?: GraphLoaders
}) {
  const { loadEntity, loadMethod } = loaders
  const { readOnly } = useScope(projectId)
  const router = useRouter()
  const { resolvedTheme } = useTheme()
  const [hidden, setHidden] = useState<ReadonlySet<NodeKind>>(new Set())
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [loading, setLoading] = useState<Loading | null>(null)
  const [query, setQuery] = useState("")
  const [notFound, setNotFound] = useState(false)

  const byId = useMemo(
    () => new Map(graph.nodes.map((n) => [n.id, n])),
    [graph]
  )
  const counts = useMemo(() => {
    const c: Record<NodeKind, number> = {
      paper: 0,
      model: 0,
      dataset: 0,
      metric: 0,
    }
    for (const n of graph.nodes) c[n.kind] += 1
    return c
  }, [graph])

  // Selecting starts reading the panel's details at once, in the click itself.
  const select = useCallback(
    (id: string | null) => {
      setSelectedId(id)
      const node = id ? byId.get(id) : undefined
      if (!node) return setLoading(null)
      setLoading(
        node.kind === "paper"
          ? { id: node.id, method: loadMethod(node.id) }
          : { id: node.id, entity: loadEntity(projectId, node.id) }
      )
      // A hidden type is shown again when one of its nodes is chosen.
      setHidden((h) => {
        if (!h.has(node.kind)) return h
        const next = new Set(h)
        next.delete(node.kind)
        return next
      })
    },
    [byId, projectId, loadEntity, loadMethod]
  )

  const changed = () => {
    router.refresh()
    if (selectedId) select(selectedId)
  }

  const find = (event: React.FormEvent) => {
    event.preventDefault()
    const wanted = query.trim().toLocaleLowerCase()
    if (!wanted) return
    const match =
      graph.nodes.find((n) => n.label.toLocaleLowerCase() === wanted) ??
      graph.nodes.find((n) => n.label.toLocaleLowerCase().includes(wanted))
    setNotFound(!match)
    if (match) select(match.id)
  }

  const toggle = (kind: NodeKind) =>
    setHidden((h) => {
      const next = new Set(h)
      if (next.has(kind)) next.delete(kind)
      else next.add(kind)
      return next
    })

  const node = selectedId ? byId.get(selectedId) : undefined
  const verified = graph.edges.filter((e) => e.evidence !== "unverified").length

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <div
          role="group"
          aria-label="Show node types"
          className="flex flex-wrap gap-1.5"
        >
          {NODE_KINDS.map(({ kind, label }) => {
            const shown = !hidden.has(kind)
            return (
              <button
                key={kind}
                type="button"
                aria-pressed={shown}
                onClick={() => toggle(kind)}
                className={cn(
                  "inline-flex h-8 items-center gap-1.5 rounded-full border px-3 text-sm transition-colors hover:bg-accent focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none",
                  shown
                    ? "bg-background"
                    : "border-dashed text-muted-foreground"
                )}
              >
                <KindMark
                  kind={kind}
                  className={cn("size-2.5", !shown && "opacity-30")}
                />
                {label}
                <span className="text-xs text-muted-foreground tabular-nums">
                  {counts[kind]}
                </span>
              </button>
            )
          })}
        </div>
        <form
          onSubmit={find}
          role="search"
          className="relative ml-auto w-full sm:w-56"
        >
          <Search
            aria-hidden
            className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            aria-label="Find a name or paper"
            placeholder="Find a name…"
            list="graph-names"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              setNotFound(false)
            }}
            aria-invalid={notFound || undefined}
            className="h-8 pl-8"
          />
          <datalist id="graph-names">
            {graph.nodes.map((n) => (
              <option key={n.id} value={n.label} />
            ))}
          </datalist>
        </form>
        {!readOnly && (
          <MergeDialog
            projectId={projectId}
            pending={graph.pending_merges}
            onChanged={changed}
          />
        )}
      </div>
      {notFound && (
        <p role="status" className="text-sm text-muted-foreground">
          Nothing in the graph matches “{query.trim()}”.
        </p>
      )}

      <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="relative h-[calc(100svh-14rem)] min-h-[28rem] overflow-hidden rounded-xl border bg-[radial-gradient(circle,var(--border)_1px,transparent_1px)] [background-size:22px_22px]">
          <GraphCanvas
            graph={graph}
            hidden={hidden}
            selectedId={selectedId}
            onSelect={select}
            dark={resolvedTheme === "dark"}
          />
          <Legend />
        </div>

        <aside
          aria-label="Details"
          className="rounded-xl border bg-card p-5 lg:h-[calc(100svh-14rem)] lg:min-h-[28rem] lg:overflow-y-auto"
        >
          {node && loading?.id === node.id ? (
            <Suspense key={node.id} fallback={<PanelSkeleton />}>
              {"method" in loading ? (
                <PaperPanel
                  projectId={projectId}
                  node={node}
                  graph={graph}
                  method={loading.method}
                  onSelect={select}
                  retry={() => select(node.id)}
                />
              ) : (
                <EntityPanel
                  projectId={projectId}
                  node={node}
                  graph={graph}
                  entity={loading.entity}
                  onSelect={select}
                  retry={() => select(node.id)}
                  onChanged={changed}
                />
              )}
            </Suspense>
          ) : (
            <Overview graph={graph} counts={counts} verified={verified} />
          )}
        </aside>
      </div>
    </div>
  )
}

function Overview({
  graph,
  counts,
  verified,
}: {
  graph: ProjectGraph
  counts: Record<NodeKind, number>
  verified: number
}) {
  const names = counts.model + counts.dataset + counts.metric
  // Names used by more than one paper are what connect the project.
  const shared = graph.nodes
    .filter((n) => n.kind !== "paper" && n.degree > 1)
    .sort((a, b) => b.degree - a.degree)
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-1">
        <h2 className="text-lg font-semibold">This project&apos;s graph</h2>
        <p className="text-sm text-muted-foreground">
          {counts.paper} papers linked through {names} names. Click a shape to
          see where each link comes from.
        </p>
      </div>
      <dl className="grid grid-cols-2 gap-3">
        <Stat label="Shared names" value={shared.length} />
        <Stat
          label="Links found in the PDF"
          value={`${verified} of ${graph.edges.length}`}
        />
      </dl>
      {shared.length > 0 && (
        <section className="flex flex-col gap-2">
          <h3 className="text-sm font-medium">Most shared</h3>
          <ul className="flex flex-col gap-1.5 text-sm">
            {shared.slice(0, 8).map((n) => (
              <li key={n.id} className="flex items-center gap-2">
                <KindMark kind={n.kind} className="size-2.5" />
                <span className="min-w-0 flex-1 truncate">{n.label}</span>
                <span className="text-muted-foreground tabular-nums">
                  {n.degree} papers
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
      {graph.papers_without_names > 0 && (
        <p className="flex gap-2 rounded-lg bg-muted p-3 text-sm text-muted-foreground">
          <Info aria-hidden className="mt-0.5 size-4 shrink-0" />
          {graph.papers_without_names === 1
            ? "1 paper has fields but no model, dataset or metric names, so it isn't drawn."
            : `${graph.papers_without_names} papers have fields but no model, dataset or metric names, so they aren't drawn.`}
        </p>
      )}
    </div>
  )
}

function Stat({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="rounded-lg border p-3">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="text-xl font-semibold tabular-nums">{value}</dd>
    </div>
  )
}

function Legend() {
  return (
    <div className="pointer-events-none absolute top-3 left-3 flex flex-col gap-1.5 rounded-lg border bg-background/90 px-3 py-2 text-xs text-muted-foreground backdrop-blur-sm">
      <span className="flex items-center gap-2">
        <svg aria-hidden width="22" height="4">
          <line
            x1="0"
            y1="2"
            x2="22"
            y2="2"
            stroke="currentColor"
            strokeWidth="1.5"
          />
        </svg>
        Found in the PDF
      </span>
      <span className="flex items-center gap-2">
        <svg aria-hidden width="22" height="4">
          <line
            x1="0"
            y1="2"
            x2="22"
            y2="2"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeDasharray="4 3"
          />
        </svg>
        Unverified: check it yourself
      </span>
      <span>Bigger shapes: used by more papers</span>
    </div>
  )
}

function PanelSkeleton() {
  return (
    <div role="status" className="flex flex-col gap-3">
      <span className="sr-only">Loading details</span>
      <Skeleton className="h-4 w-20" />
      <Skeleton className="h-6 w-3/4" />
      <Skeleton className="h-4 w-1/3" />
      <Skeleton className="mt-3 h-24 w-full" />
      <Skeleton className="h-24 w-full" />
    </div>
  )
}
