"use client"

import {
  RouteError,
  type RouteErrorProps,
} from "@/components/states/route-error"

// Catches errors in pages inside the app, so the sidebar stays usable.
export default function AppError(props: RouteErrorProps) {
  return <RouteError {...props} />
}
