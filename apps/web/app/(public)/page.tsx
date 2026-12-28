import type { Metadata } from "next"
import Link from "next/link"
import {
  ArrowRight,
  FileSearch,
  FileUp,
  Quote,
  ShieldCheck,
  Table2,
  Waypoints,
} from "lucide-react"

import { Button } from "@/components/ui/button"
import { createClient } from "@/lib/supabase/server"

export const metadata: Metadata = {
  title: { absolute: "ResearchGraph: compare papers with the evidence" },
  description:
    "Turn a set of research papers into an evidence-linked comparison and knowledge graph. Every extracted value links back to its page and sentence.",
}

const STEPS = [
  {
    icon: FileUp,
    title: "Add your papers",
    text: "Search OpenAlex, paste a DOI or arXiv ID, import BibTeX, or upload PDFs. Open-access PDFs are fetched for you.",
  },
  {
    icon: Quote,
    title: "Every value has a source",
    text: "Methods, models, datasets, metrics, findings and limitations are extracted with the page and the exact sentence. One click shows it highlighted in the PDF.",
  },
  {
    icon: Waypoints,
    title: "Compare and connect",
    text: "See papers side by side, export CSV or Markdown, and explore a graph of the models, datasets and metrics they share.",
  },
]

const PRINCIPLES = [
  {
    icon: ShieldCheck,
    title: "Checked, not trusted",
    text: "Our code looks for each quote in the PDF itself. A value whose quote isn't found is marked unverified, never shown as fact.",
  },
  {
    icon: FileSearch,
    title: "You stay in control",
    text: "Correct or add any value. Your corrections are kept when a paper is processed again.",
  },
  {
    icon: Table2,
    title: "One place for the review",
    text: "Search, papers, notes, comparison and graph live in one project, instead of tabs, PDFs and spreadsheets.",
  },
]

export default async function LandingPage() {
  const supabase = await createClient()
  const { data } = await supabase.auth.getClaims()
  const signedIn = Boolean(data?.claims)

  return (
    <>
      <section className="relative overflow-hidden border-b">
        <div
          aria-hidden
          className="absolute inset-0 bg-[radial-gradient(circle,var(--border)_1px,transparent_1px)] [mask-image:radial-gradient(ellipse_at_center,black_40%,transparent_75%)] [background-size:24px_24px]"
        />
        <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-6 py-20 lg:grid-cols-[1.1fr_1fr] lg:py-28">
          <div className="flex flex-col gap-6">
            <p className="w-fit rounded-full border bg-background px-3 py-1 text-sm text-muted-foreground">
              For literature reviews of 20–100 papers
            </p>
            <h1 className="text-4xl font-semibold tracking-tight text-balance sm:text-5xl">
              Compare research papers, with the evidence one click away.
            </h1>
            <p className="max-w-xl text-lg text-pretty text-muted-foreground">
              ResearchGraph reads your papers, extracts what each one did and
              found, and links every value to the sentence it came from. Then it
              lines them up in a table and a graph.
            </p>
            <div className="flex flex-wrap gap-3">
              {signedIn ? (
                <Button asChild size="lg">
                  <Link href="/projects">
                    Open your projects
                    <ArrowRight aria-hidden />
                  </Link>
                </Button>
              ) : (
                <Button asChild size="lg">
                  <Link href="/login">
                    Sign up free
                    <ArrowRight aria-hidden />
                  </Link>
                </Button>
              )}
              <Button asChild size="lg" variant="outline">
                <Link href="/tools">Browse research tools</Link>
              </Button>
            </div>
          </div>
          <GraphDrawing />
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 py-20">
        <h2 className="text-2xl font-semibold tracking-tight">How it works</h2>
        <ol className="mt-8 grid gap-6 md:grid-cols-3">
          {STEPS.map((step, index) => (
            <li
              key={step.title}
              className="flex flex-col gap-3 rounded-xl border bg-card p-6"
            >
              <div className="flex items-center gap-3">
                <span className="flex size-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <step.icon aria-hidden className="size-5" />
                </span>
                <span className="text-sm text-muted-foreground">
                  Step {index + 1}
                </span>
              </div>
              <h3 className="text-lg font-semibold">{step.title}</h3>
              <p className="text-muted-foreground">{step.text}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="border-y bg-muted/40">
        <div className="mx-auto max-w-6xl px-6 py-20">
          <h2 className="text-2xl font-semibold tracking-tight">
            Evidence first
          </h2>
          <ul className="mt-8 grid gap-8 md:grid-cols-3">
            {PRINCIPLES.map((p) => (
              <li key={p.title} className="flex flex-col gap-2">
                <p.icon aria-hidden className="size-6 text-primary" />
                <h3 className="font-semibold">{p.title}</h3>
                <p className="text-muted-foreground">{p.text}</p>
              </li>
            ))}
          </ul>
          <p className="mt-10 max-w-2xl text-sm text-muted-foreground">
            What it isn&apos;t: ResearchGraph doesn&apos;t decide what&apos;s
            novel or where the research gaps are. It shows you what the papers
            say and where, so you can judge for yourself.
          </p>
        </div>
      </section>

      <section className="mx-auto flex max-w-6xl flex-col items-center gap-5 px-6 py-20 text-center">
        <h2 className="text-2xl font-semibold tracking-tight text-balance">
          Start your next literature review with the sources attached.
        </h2>
        <Button asChild size="lg">
          <Link href={signedIn ? "/projects" : "/login"}>
            {signedIn ? "Open your projects" : "Sign up free"}
            <ArrowRight aria-hidden />
          </Link>
        </Button>
      </section>
    </>
  )
}

/**
 * A decorative drawing in the graph's colours and shapes: papers (squares) linked
 * to models (circles), datasets (hexagons) and metrics (diamonds). No data.
 */
function GraphDrawing() {
  const papers = [
    [70, 70],
    [250, 50],
    [330, 230],
    [90, 280],
  ]
  const names: [number, number, "model" | "dataset" | "metric", number][] = [
    [170, 150, "dataset", 22],
    [300, 140, "model", 15],
    [200, 280, "metric", 14],
    [40, 175, "model", 11],
    [390, 90, "dataset", 11],
  ]
  const links = [
    [0, 0],
    [1, 0],
    [2, 0],
    [3, 0],
    [1, 1],
    [2, 1],
    [2, 2],
    [3, 2],
    [0, 3],
    [3, 3],
    [1, 4],
    [0, 2],
  ] // fmt: skip
  const fill = {
    model: "fill-[#0891b2] dark:fill-[#22d3ee]",
    dataset: "fill-[#059669] dark:fill-[#34d399]",
    metric: "fill-[#c026d3] dark:fill-[#e879f9]",
  }
  return (
    <svg
      aria-hidden
      viewBox="0 0 430 330"
      className="w-full max-w-lg justify-self-center rounded-2xl border bg-background/80 p-4 shadow-sm"
    >
      {links.map(([p, n], i) => (
        <line
          key={i}
          x1={papers[p][0]}
          y1={papers[p][1]}
          x2={names[n][0]}
          y2={names[n][1]}
          strokeWidth={1.5}
          strokeDasharray={i % 5 === 4 ? "5 4" : undefined}
          className="stroke-zinc-300 dark:stroke-zinc-600"
        />
      ))}
      {names.map(([x, y, kind, r]) =>
        kind === "dataset" ? (
          <polygon
            key={`${x}-${y}`}
            points={[0, 60, 120, 180, 240, 300]
              .map((a) => {
                const rad = (a * Math.PI) / 180
                return `${x + r * Math.cos(rad)},${y + r * Math.sin(rad)}`
              })
              .join(" ")}
            className={fill.dataset}
          />
        ) : kind === "metric" ? (
          <rect
            key={`${x}-${y}`}
            x={x - r}
            y={y - r}
            width={r * 2}
            height={r * 2}
            rx={3}
            transform={`rotate(45 ${x} ${y})`}
            className={fill.metric}
          />
        ) : (
          <circle
            key={`${x}-${y}`}
            cx={x}
            cy={y}
            r={r}
            className={fill.model}
          />
        )
      )}
      {papers.map(([x, y]) => (
        <rect
          key={`${x}-${y}`}
          x={x - 15}
          y={y - 15}
          width={30}
          height={30}
          rx={6}
          className="fill-[#4f46e5] dark:fill-[#818cf8]"
        />
      ))}
    </svg>
  )
}
