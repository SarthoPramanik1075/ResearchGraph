import type { Metadata } from "next"

import { ToolsBrowser } from "@/components/tools/tools-browser"
import { TOOLS } from "@/lib/tools"

export const metadata: Metadata = {
  title: "Tools Directory",
  description:
    "Research tools for finding, reading, organising and writing, checked by hand on their official sites.",
}

export default function ToolsPage() {
  const checked = TOOLS.map((t) => t.checked)
    .sort()
    .at(-1)
  return (
    <div className="mx-auto flex max-w-6xl flex-col gap-6 px-6 py-10">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-semibold tracking-tight">
          Tools Directory
        </h1>
        <p className="max-w-2xl text-muted-foreground">
          Tools for finding, reading, organising and writing research. Every
          entry was checked by hand on the tool&apos;s official site
          {checked && (
            <>
              {" "}
              (last on <FormattedDate iso={checked} />)
            </>
          )}
          . Prices change: check the site before you rely on them.
        </p>
      </div>
      <ToolsBrowser tools={TOOLS} />
    </div>
  )
}

function FormattedDate({ iso }: { iso: string }) {
  return (
    <time dateTime={iso}>
      {new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", {
        day: "numeric",
        month: "short",
        year: "numeric",
        timeZone: "UTC",
      })}
    </time>
  )
}
