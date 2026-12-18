import type { Metadata } from "next"
import { CircleCheck, CircleX, LoaderCircle, TriangleAlert } from "lucide-react"

import { ThemeToggle } from "@/components/theme-toggle"
import { Button } from "@/components/ui/button"

export const metadata: Metadata = { title: "Theme check" }

// Class names are written out in full because Tailwind only generates
// classes that it can find as complete text.
const statuses = [
  {
    label: "Success",
    icon: CircleCheck,
    className: "bg-success/10 text-success",
  },
  {
    label: "Unverified",
    icon: TriangleAlert,
    className: "bg-warning/10 text-warning",
  },
  { label: "Error", icon: CircleX, className: "bg-error/10 text-error" },
  {
    label: "In progress",
    icon: LoaderCircle,
    className: "bg-in-progress/10 text-in-progress",
  },
]

const nodes = [
  { label: "Paper", className: "bg-node-paper" },
  { label: "Method", className: "bg-node-method" },
  { label: "Model", className: "bg-node-model" },
  { label: "Dataset", className: "bg-node-dataset" },
  { label: "Metric", className: "bg-node-metric" },
]

export default function ThemeCheckPage() {
  return (
    <main className="mx-auto max-w-3xl space-y-10 p-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Theme check</h1>
        <ThemeToggle />
      </div>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Text and buttons</h2>
        <p>Body text uses IBM Plex Sans at 16px. Headings use Space Grotesk.</p>
        <p className="text-muted-foreground">
          Muted text is for less important details.
        </p>
        <p className="font-mono text-sm">Monospace is for IDs and DOIs.</p>
        <div className="flex flex-wrap gap-2">
          <Button>Primary</Button>
          <Button variant="outline">Outline</Button>
          <Button variant="secondary">Secondary</Button>
          <Button variant="destructive">Delete</Button>
          <Button disabled>Disabled</Button>
          <Button variant="link">Link</Button>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Status colors</h2>
        <ul className="flex flex-wrap gap-2">
          {statuses.map(({ label, icon: Icon, className }) => (
            <li
              key={label}
              className={`flex items-center gap-1.5 rounded-md px-2.5 py-1 text-sm font-medium ${className}`}
            >
              <Icon className="size-4" aria-hidden />
              {label}
            </li>
          ))}
        </ul>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Graph node colors</h2>
        <ul className="flex flex-wrap gap-6">
          {nodes.map(({ label, className }) => (
            <li key={label} className="flex items-center gap-2 text-sm">
              <span
                className={`size-5 rounded-full border-2 border-node-outline ${className}`}
                aria-hidden
              />
              {label}
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}
