"use client"

import { use, useState, useTransition } from "react"
import Link from "next/link"
import { ArrowUpRight, GitMerge, RotateCw } from "lucide-react"

import {
  mergeNames,
  renameEntity,
  type Result,
} from "@/app/(app)/projects/[projectId]/graph/actions"
import { KindMark } from "@/components/graph/kind-mark"
import { useScope } from "@/components/project-scope"
import { EvidenceMark } from "@/components/paper/evidence-mark"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Separator } from "@/components/ui/separator"
import {
  NODE_KINDS,
  type EntityDetail,
  type GraphNode,
  type Item,
  type ProjectGraph,
} from "@/lib/paper-format"
import { cn } from "@/lib/utils"

const ONE = Object.fromEntries(NODE_KINDS.map((k) => [k.kind, k.one]))

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`

function PanelError({ error, retry }: { error: string; retry: () => void }) {
  return (
    <div className="flex flex-col items-start gap-3 text-sm">
      <p>{error}</p>
      <Button size="sm" variant="outline" onClick={retry}>
        <RotateCw aria-hidden />
        Try again
      </Button>
    </div>
  )
}

function Heading({ node }: { node: GraphNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="flex items-center gap-1.5 text-xs font-medium tracking-wide text-muted-foreground uppercase">
        <KindMark kind={node.kind} className="size-2.5" />
        {ONE[node.kind]}
      </span>
      <h2 className="text-lg leading-snug font-semibold">{node.label}</h2>
    </div>
  )
}

/** A quote, shortened, with the page and how sure we are. */
function ItemLine({
  item,
  href,
}: {
  item: Pick<Item, "id" | "value" | "quote" | "page" | "evidence">
  href: string
}) {
  const unverified = item.evidence === "unverified"
  return (
    <li className="flex flex-col gap-0.5">
      <Link
        href={`${href}?item=${item.id}`}
        className={cn(
          "underline-offset-4 hover:underline",
          unverified && "text-muted-foreground"
        )}
      >
        {item.value}
      </Link>
      {item.quote && (
        <q className="line-clamp-3 text-sm text-muted-foreground italic">
          {item.quote}
        </q>
      )}
      <span>
        <EvidenceMark item={item} />
      </span>
    </li>
  )
}

export function PaperPanel({
  projectId,
  node,
  graph,
  method,
  onSelect,
  retry,
}: {
  projectId: string
  node: GraphNode
  graph: ProjectGraph
  method: Promise<Result<Item[]>>
  onSelect: (id: string) => void
  retry: () => void
}) {
  const result = use(method)
  const href = `${useScope(projectId).base}/papers/${node.id}`
  const linked = new Set(
    graph.edges.filter((e) => e.paper_id === node.id).map((e) => e.entity_id)
  )
  const names = graph.nodes.filter((n) => linked.has(n.id))

  return (
    <div className="flex flex-col gap-5">
      <Heading node={node} />
      <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
        {node.year && <span>{node.year}</span>}
        <Button asChild size="sm" variant="outline" className="ml-auto">
          <Link href={href}>
            Open paper
            <ArrowUpRight aria-hidden />
          </Link>
        </Button>
      </div>

      <section className="flex flex-col gap-2">
        <h3 className="text-sm font-medium">Method</h3>
        {result.error !== null ? (
          <PanelError error={result.error} retry={retry} />
        ) : result.data.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            No method was extracted from this paper.
          </p>
        ) : (
          <ul className="flex flex-col gap-3">
            {result.data.map((item) => (
              <ItemLine key={item.id} item={item} href={href} />
            ))}
          </ul>
        )}
      </section>

      {NODE_KINDS.filter((k) => k.kind !== "paper").map(({ kind, label }) => {
        const ofKind = names.filter((n) => n.kind === kind)
        if (ofKind.length === 0) return null
        return (
          <section key={kind} className="flex flex-col gap-2">
            <h3 className="text-sm font-medium">{label}</h3>
            <ul className="flex flex-wrap gap-1.5">
              {ofKind.map((n) => (
                <li key={n.id}>
                  <Button
                    size="sm"
                    variant="outline"
                    className="h-7 gap-1.5 rounded-full px-2.5 font-normal"
                    onClick={() => onSelect(n.id)}
                  >
                    <KindMark kind={kind} className="size-2" />
                    {n.label}
                  </Button>
                </li>
              ))}
            </ul>
          </section>
        )
      })}
    </div>
  )
}

export function EntityPanel({
  projectId,
  node,
  graph,
  entity,
  onSelect,
  retry,
  onChanged,
}: {
  projectId: string
  node: GraphNode
  graph: ProjectGraph
  entity: Promise<Result<EntityDetail>>
  onSelect: (id: string) => void
  retry: () => void
  /** After a rename or a merge: the graph and this panel are read again. */
  onChanged: () => void
}) {
  const result = use(entity)
  const { base, readOnly } = useScope(projectId)
  if (result.error !== null)
    return (
      <div className="flex flex-col gap-5">
        <Heading node={node} />
        <PanelError error={result.error} retry={retry} />
      </div>
    )
  const detail = result.data
  const others = detail.aliases.filter((a) => a !== detail.name)

  return (
    <div className="flex flex-col gap-5">
      <Heading node={{ ...node, label: detail.name }} />
      <p className="text-sm text-muted-foreground">
        Used by {plural(detail.papers.length, "paper")}
      </p>

      {others.length > 0 && (
        <section className="flex flex-col gap-2">
          <h3 className="text-sm font-medium">Also written as</h3>
          <ul className="flex flex-wrap gap-1.5">
            {others.map((alias) => (
              <li key={alias}>
                <Badge variant="secondary" className="font-normal">
                  {alias}
                </Badge>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="flex flex-col gap-3">
        <h3 className="text-sm font-medium">Papers</h3>
        <ul className="flex flex-col gap-4">
          {detail.papers.map((paper) => (
            <li key={paper.id} className="flex flex-col gap-2">
              <button
                type="button"
                onClick={() => onSelect(paper.id)}
                className="flex items-start gap-1.5 text-left text-sm font-medium underline-offset-4 hover:underline"
              >
                <KindMark kind="paper" className="mt-1 size-2.5" />
                <span>
                  {paper.title}
                  {paper.year && (
                    <span className="font-normal text-muted-foreground">
                      {" "}
                      ({paper.year})
                    </span>
                  )}
                </span>
              </button>
              <ul className="flex flex-col gap-2 border-l pl-4">
                {paper.items.map((item) => (
                  <ItemLine
                    key={item.id}
                    item={item}
                    href={`${base}/papers/${paper.id}`}
                  />
                ))}
              </ul>
            </li>
          ))}
        </ul>
      </section>

      {!readOnly && <Separator />}
      {!readOnly && (
        <Corrections
          key={detail.id + detail.name}
          projectId={projectId}
          detail={detail}
          candidates={graph.nodes
            .filter((n) => n.kind === detail.type && n.id !== detail.id)
            .sort((a, b) => a.label.localeCompare(b.label))}
          onChanged={onChanged}
        />
      )}
    </div>
  )
}

/** Choose the name shown, or merge another name into this one. */
function Corrections({
  projectId,
  detail,
  candidates,
  onChanged,
}: {
  projectId: string
  detail: EntityDetail
  candidates: GraphNode[]
  onChanged: () => void
}) {
  const [name, setName] = useState(detail.name)
  const [other, setOther] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [pending, start] = useTransition()
  const chosen = candidates.find((c) => c.id === other)

  const run = (work: () => Promise<{ error: string | null }>) =>
    start(async () => {
      setError(null)
      const { error } = await work()
      if (error) setError(error)
      else onChanged()
    })

  return (
    <section className="flex flex-col gap-4">
      {detail.aliases.length > 1 && (
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="shown-name">Name shown</Label>
          <div className="flex gap-2">
            <NativeSelect
              id="shown-name"
              className="min-w-0 flex-1"
              value={name}
              onChange={(e) => setName(e.target.value)}
            >
              {detail.aliases.map((alias) => (
                <NativeSelectOption key={alias} value={alias}>
                  {alias}
                </NativeSelectOption>
              ))}
            </NativeSelect>
            <Button
              variant="outline"
              disabled={pending || name === detail.name}
              onClick={() =>
                run(() => renameEntity(projectId, detail.id, name))
              }
            >
              Save
            </Button>
          </div>
        </div>
      )}

      {candidates.length > 0 && (
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="same-as">Same as another {ONE[detail.type]}?</Label>
          <div className="flex gap-2">
            <NativeSelect
              id="same-as"
              className="min-w-0 flex-1"
              value={other}
              onChange={(e) => setOther(e.target.value)}
            >
              <NativeSelectOption value="">Choose a name…</NativeSelectOption>
              {candidates.map((c) => (
                <NativeSelectOption key={c.id} value={c.id}>
                  {c.label}
                </NativeSelectOption>
              ))}
            </NativeSelect>
            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button variant="outline" disabled={pending || !chosen}>
                  <GitMerge aria-hidden />
                  Merge
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>Merge these names?</AlertDialogTitle>
                  <AlertDialogDescription>
                    “{chosen?.label}” and its papers join “{detail.name}”. A
                    merge can&apos;t be undone yet, so check that they are the
                    same {ONE[detail.type]}.
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>Cancel</AlertDialogCancel>
                  <AlertDialogAction
                    onClick={() =>
                      chosen &&
                      run(() => mergeNames(projectId, detail.id, chosen.id))
                    }
                  >
                    Merge
                  </AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          </div>
        </div>
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </section>
  )
}
