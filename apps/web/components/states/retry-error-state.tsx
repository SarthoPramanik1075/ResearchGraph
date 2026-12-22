"use client"

import { useRouter } from "next/navigation"

import { ErrorState } from "@/components/states/error-state"

/** An ErrorState for server pages: "Try again" loads the page again. */
export function RetryErrorState(props: { title: string; description: string }) {
  const router = useRouter()
  return <ErrorState {...props} onRetry={() => router.refresh()} />
}
