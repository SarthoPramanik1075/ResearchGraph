import Form from "next/form"
import { Search } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { PAPER_TYPES } from "@/lib/paper-format"

type Values = { q?: string; from?: number; to?: number; type?: string }

/** A plain GET form: the search lives in the address, so it can be shared and reloaded. */
export function SearchForm({
  values,
  project,
}: {
  values: Values
  /** Kept, so a new search still adds to the project it was opened from. */
  project?: string
}) {
  const thisYear = new Date().getFullYear()
  return (
    <Form action="/search" className="flex flex-col gap-3">
      {project && <input type="hidden" name="project" value={project} />}
      <div className="flex gap-2">
        <Input
          name="q"
          type="search"
          required
          maxLength={300}
          defaultValue={values.q}
          aria-label="Words to search for"
          placeholder="For example: vision transformer image classification"
        />
        <Button type="submit">
          <Search aria-hidden /> Search
        </Button>
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
        <div className="flex items-center gap-2">
          <Label htmlFor="from">Years</Label>
          <Input
            id="from"
            name="from"
            type="number"
            min={1000}
            max={thisYear + 1}
            defaultValue={values.from}
            placeholder="From"
            className="w-24"
          />
          <span aria-hidden>–</span>
          <Input
            name="to"
            type="number"
            min={1000}
            max={thisYear + 1}
            defaultValue={values.to}
            placeholder="To"
            aria-label="To year"
            className="w-24"
          />
        </div>
        <div className="flex items-center gap-2">
          <Label htmlFor="type">Type</Label>
          <NativeSelect id="type" name="type" defaultValue={values.type ?? ""}>
            <NativeSelectOption value="">Any</NativeSelectOption>
            {PAPER_TYPES.map((type) => (
              <NativeSelectOption key={type.value} value={type.value}>
                {type.label}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </div>
      </div>
    </Form>
  )
}
