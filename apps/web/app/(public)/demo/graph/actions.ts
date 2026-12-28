"use server"

import type { Result } from "@/app/(app)/projects/[projectId]/graph/actions"
import { ApiError } from "@/lib/api"
import { getDemoEntity, getDemoItems } from "@/lib/demo"
import type { EntityDetail, Item } from "@/lib/paper-format"

async function attempt<T>(work: () => Promise<T>): Promise<Result<T>> {
  try {
    return { data: await work(), error: null }
  } catch (error) {
    if (error instanceof ApiError && error.status === 0)
      return {
        data: null,
        error: "The server can't be reached. Please try again in a minute.",
      }
    return { data: null, error: "That didn't load. Please try again." }
  }
}

// The demo's side panels. The project id is the demo's own; the API knows which.
export async function loadDemoEntity(_projectId: string, entityId: string) {
  return attempt<EntityDetail>(() => getDemoEntity(entityId))
}

export async function loadDemoMethod(paperId: string) {
  return attempt<Item[]>(async () =>
    (await getDemoItems(paperId)).filter((item) => item.field === "method")
  )
}
