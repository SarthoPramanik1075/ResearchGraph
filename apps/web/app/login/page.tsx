import type { Metadata } from "next"

import { SignInButtons } from "@/components/auth/sign-in-buttons"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { safeNext } from "@/lib/safe-next"

export const metadata: Metadata = { title: "Sign in" }

const errors: Record<string, string> = {
  "not-invited":
    "ResearchGraph is invite-only for now, and this account isn't on the list. Try another account, or ask for an invitation.",
  "sign-in-failed": "Signing in didn't work. Please try again.",
  expired: "Your session ended. Please sign in again.",
  unavailable:
    "You signed in, but our server didn't answer. It may be waking up, which can take a minute. Please try again.",
}

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ error?: string; next?: string }>
}) {
  const { error, next } = await searchParams
  const message = error ? (errors[error] ?? errors["sign-in-failed"]) : null

  return (
    <main className="flex min-h-svh items-center justify-center bg-muted/40 p-6">
      <Card className="w-full max-w-sm">
        <CardHeader className="text-center">
          <CardTitle>
            <h1 className="text-2xl font-semibold">ResearchGraph</h1>
          </CardTitle>
          <CardDescription>Compare papers with linked evidence</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          {message && (
            <p
              role="alert"
              className="rounded-md bg-error/10 p-3 text-sm text-error"
            >
              {message}
            </p>
          )}
          <SignInButtons next={safeNext(next)} />
        </CardContent>
      </Card>
    </main>
  )
}
