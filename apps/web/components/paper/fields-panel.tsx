"use client"

import { useState, useTransition } from "react"
import {
  AlertTriangle,
  BadgeCheck,
  Clock,
  FileQuestion,
  Loader2,
  Lock,
  Pencil,
  Plus,
  Sparkles,
  Table2,
  Trash2,
  XCircle,
  type LucideIcon,
} from "lucide-react"

import {
  addItem,
  changeItem,
  removeItem,
} from "@/app/(app)/projects/[projectId]/papers/[paperId]/actions"
import { confirmPdf } from "@/app/(app)/projects/[projectId]/papers/actions"
import { ItemDialog } from "@/components/paper/item-dialog"
import { useScope } from "@/components/project-scope"
import { ProcessButton } from "@/components/papers/paper-status"
import { EmptyState } from "@/components/states/empty-state"
import {
  AlertDialog,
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
import { FIELDS, isWaiting, type Item, type Paper } from "@/lib/paper-format"
import { cn } from "@/lib/utils"

export function FieldsPanel({
  projectId,
  paper,
  items,
  activeId,
  onSource,
}: {
  projectId: string
  paper: Paper
  items: Item[]
  activeId: string | null
  onSource: (item: Item) => void
}) {
  const [verifiedOnly, setVerifiedOnly] = useState(false)
  const { readOnly } = useScope(projectId)

  // Before reading there is nothing to check a quote against.
  if (paper.status !== "ready" && readOnly)
    return (
      <p className="p-6 text-sm text-muted-foreground">
        This paper hasn&apos;t been read yet.
      </p>
    )
  if (paper.status !== "ready")
    return (
      <div className="flex flex-1 items-center overflow-auto">
        <NoItems projectId={projectId} paper={paper} />
      </div>
    )

  const unverified = items.filter((i) => i.evidence === "unverified").length
  const shown = verifiedOnly
    ? items.filter((i) => i.evidence !== "unverified")
    : items

  return (
    <>
      <div className="flex flex-wrap items-center gap-2 border-b p-3">
        <div role="group" aria-label="Show" className="flex gap-1">
          <Button
            size="sm"
            variant={verifiedOnly ? "ghost" : "secondary"}
            aria-pressed={!verifiedOnly}
            onClick={() => setVerifiedOnly(false)}
          >
            All
          </Button>
          <Button
            size="sm"
            variant={verifiedOnly ? "secondary" : "ghost"}
            aria-pressed={verifiedOnly}
            onClick={() => setVerifiedOnly(true)}
          >
            Found in the PDF only
          </Button>
        </div>
        <p className="text-xs text-muted-foreground">
          {items.length === 1 ? "1 item" : `${items.length} items`}
          {unverified > 0 && ` · ${unverified} unverified`}
        </p>
      </div>
      {!readOnly && (
        <ExtractionNotice
          projectId={projectId}
          paper={paper}
          aiItems={items.filter((i) => i.origin === "ai" || i.edited).length}
        />
      )}
      <div className="flex-1 overflow-auto p-3">
        {FIELDS.map(({ name, label }) => {
          const fieldItems = shown.filter((i) => i.field === name)
          return (
            <section key={name} className="mb-5">
              <div className="mb-2 flex items-center justify-between gap-2">
                <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                  {label}
                </h3>
                {!readOnly && (
                  <ItemDialog
                    title={`Add to ${label.toLowerCase()}`}
                    pageCount={paper.page_count}
                    onSave={(input) =>
                      addItem(projectId, paper.id, name, input)
                    }
                    trigger={
                      <Button
                        variant="ghost"
                        size="sm"
                        className="h-7"
                        aria-label={`Add to ${label}`}
                      >
                        <Plus aria-hidden /> Add
                      </Button>
                    }
                  />
                )}
              </div>
              {fieldItems.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  {verifiedOnly
                    ? "Nothing found in the PDF."
                    : paper.extraction === "done"
                      ? "Not stated in this paper."
                      : "Nothing yet."}
                </p>
              ) : (
                <ul className="flex flex-col gap-2">
                  {fieldItems.map((item) => (
                    <ItemRow
                      key={item.id}
                      projectId={projectId}
                      paper={paper}
                      item={item}
                      active={item.id === activeId}
                      onSource={() => onSource(item)}
                    />
                  ))}
                </ul>
              )}
            </section>
          )
        })}
      </div>
    </>
  )
}

function ItemRow({
  projectId,
  paper,
  item,
  active,
  onSource,
}: {
  projectId: string
  paper: Paper
  item: Item
  active: boolean
  onSource: () => void
}) {
  const unverified = item.evidence === "unverified"
  const { readOnly } = useScope(projectId)
  return (
    <li
      className={cn(
        "rounded-md border border-transparent p-2",
        active && "border-link/40 bg-muted/50"
      )}
    >
      <p className={cn(unverified && "text-muted-foreground")}>{item.value}</p>
      <div className="mt-1 flex flex-wrap items-center gap-2 text-xs">
        <EvidenceBadge item={item} />
        {item.origin === "user" && (
          <Badge variant="secondary">
            {readOnly
              ? item.edited
                ? "Corrected by hand"
                : "Added by hand"
              : item.edited
                ? "Edited by you"
                : "Added by you"}
          </Badge>
        )}
        {item.page !== null && (
          <Button
            variant="link"
            size="sm"
            className="h-auto p-0 text-xs"
            onClick={onSource}
            aria-label={`Show the source of “${item.value}” on page ${item.page}`}
          >
            p.{item.page} {unverified ? "(quote not found)" : "source"}
          </Button>
        )}
        {!readOnly && (
          <span className="ml-auto flex gap-1">
            <ItemDialog
              title="Edit item"
              pageCount={paper.page_count}
              initial={item}
              onSave={(input) =>
                changeItem(projectId, paper.id, item.id, item, input)
              }
              trigger={
                <Button
                  variant="ghost"
                  size="icon"
                  className="size-7"
                  aria-label={`Edit “${item.value}”`}
                >
                  <Pencil aria-hidden />
                </Button>
              }
            />
            <RemoveButton projectId={projectId} paper={paper} item={item} />
          </span>
        )}
      </div>
      {active && item.quote && (
        <blockquote className="mt-2 border-l-2 pl-2 text-sm text-muted-foreground italic">
          {item.quote}
        </blockquote>
      )}
    </li>
  )
}

function RemoveButton({
  projectId,
  paper,
  item,
}: {
  projectId: string
  paper: Paper
  item: Item
}) {
  const [open, setOpen] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [pending, startTransition] = useTransition()
  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next)
        setError(null)
      }}
    >
      <AlertDialogTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="size-7"
          aria-label={`Remove “${item.value}”`}
        >
          <Trash2 aria-hidden />
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Remove this item?</AlertDialogTitle>
          <AlertDialogDescription>
            “{item.value}”
            {item.origin === "ai" || item.edited
              ? " stays removed when the paper is read again: the AI won’t add it back."
              : " is deleted."}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {error && (
          <p role="alert" className="text-sm text-error">
            {error}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <Button
            variant="destructive"
            disabled={pending}
            onClick={() =>
              startTransition(async () => {
                const result = await removeItem(projectId, paper.id, item.id)
                if (result.error) setError(result.error)
                else setOpen(false)
              })
            }
          >
            Remove
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

function EvidenceBadge({ item }: { item: Item }) {
  switch (item.evidence) {
    case "verified":
      return (
        <Badge variant="outline" className="border-success/40 text-success">
          <BadgeCheck aria-hidden /> Quote found
        </Badge>
      )
    case "found_in_table":
      return (
        <Badge
          variant="outline"
          title="The name is printed on this page, usually in a table, but not in a full sentence."
        >
          <Table2 aria-hidden /> Name on page
        </Badge>
      )
    default:
      return (
        <Badge
          variant="outline"
          className="border-warning/50 text-warning"
          title="The quote isn't in the PDF. Check this item yourself."
        >
          <AlertTriangle aria-hidden /> Unverified
        </Badge>
      )
  }
}

/** What happened with the AI step, above the fields, unless it went fine. */
function ExtractionNotice({
  projectId,
  paper,
  aiItems,
}: {
  projectId: string
  paper: Paper
  aiItems: number
}) {
  const readAgain = (
    <ProcessButton projectId={projectId} paper={paper} label="Read again" />
  )
  const notice = (
    icon: LucideIcon,
    title: string,
    text: string | null,
    action?: React.ReactNode
  ) => {
    const Icon = icon
    return (
      <div className="flex gap-3 border-b bg-muted/40 p-3 text-sm">
        <Icon
          aria-hidden
          className="mt-0.5 size-4 shrink-0 text-muted-foreground"
        />
        <div className="flex flex-col items-start gap-2">
          <p>
            <span className="font-medium">{title}</span>
            {text && <span className="text-muted-foreground"> {text}</span>}
          </p>
          {action}
        </div>
      </div>
    )
  }
  switch (paper.extraction) {
    case "none":
      return notice(
        Sparkles,
        "Not extracted yet.",
        "This paper was read before extraction existed. Read it again to extract its fields.",
        readAgain
      )
    case "private":
      return notice(Lock, "Not sent to the AI.", paper.extraction_reason)
    case "mismatch":
      return notice(
        FileQuestion,
        "Is this the right PDF?",
        paper.extraction_reason,
        <ConfirmButton projectId={projectId} paper={paper} />
      )
    case "over_quota":
      return notice(Clock, "Monthly limit reached.", paper.extraction_reason)
    case "waiting":
      return notice(
        Clock,
        "Waiting for the AI service.",
        paper.extraction_reason
      )
    case "failed":
      return notice(
        XCircle,
        "Extraction failed.",
        paper.extraction_reason,
        readAgain
      )
    default:
      return aiItems === 0
        ? notice(
            FileQuestion,
            "The AI found nothing",
            "in this paper that it could support with a quote. You can add items yourself."
          )
        : null
  }
}

/** Before the paper has been read. */
function NoItems({ projectId, paper }: { projectId: string; paper: Paper }) {
  if (isWaiting(paper)) {
    const working = paper.status !== "queued"
    return (
      <State
        icon={working ? Loader2 : Clock}
        title={
          paper.status === "extracting"
            ? "Extracting…"
            : working
              ? "Reading…"
              : "Waiting in line"
        }
        description={
          paper.status_reason ??
          "The fields appear here when the paper has been read. This page updates by itself."
        }
      />
    )
  }
  return (
    <State
      icon={FileQuestion}
      title="Not read yet"
      description={
        paper.status_reason ??
        "Add the paper's PDF in the Papers tab, then it is read and extracted."
      }
      action={
        paper.has_pdf ? (
          <ProcessButton projectId={projectId} paper={paper} label="Read" />
        ) : undefined
      }
    />
  )
}

function State(props: {
  icon: LucideIcon
  title: string
  description: string
  action?: React.ReactNode
}) {
  return <EmptyState {...props} />
}

function ConfirmButton({
  projectId,
  paper,
}: {
  projectId: string
  paper: Paper
}) {
  const [pending, startTransition] = useTransition()
  const [error, setError] = useState<string | null>(null)
  return (
    <div className="flex flex-col items-center gap-1">
      <Button
        size="sm"
        disabled={pending}
        onClick={() =>
          startTransition(async () => {
            setError(null)
            const result = await confirmPdf(projectId, paper.id)
            if (result.error) setError(result.error)
          })
        }
      >
        Yes, this PDF is this paper
      </Button>
      {error && (
        <p role="alert" className="text-xs text-error">
          {error}
        </p>
      )}
    </div>
  )
}
