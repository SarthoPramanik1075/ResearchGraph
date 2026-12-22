"use client"

import { useState } from "react"
import { LoaderCircle } from "lucide-react"

import { Button } from "@/components/ui/button"
import { createClient } from "@/lib/supabase/client"

const providers = [
  { id: "google", label: "Continue with Google" },
  { id: "github", label: "Continue with GitHub" },
] as const

type Provider = (typeof providers)[number]["id"]

export function SignInButtons({ next }: { next: string }) {
  const [pending, setPending] = useState<Provider | null>(null)
  const [failed, setFailed] = useState(false)

  async function signIn(provider: Provider) {
    setPending(provider)
    setFailed(false)
    const redirectTo = new URL("/auth/callback", window.location.origin)
    redirectTo.searchParams.set("next", next)
    // On success the browser leaves this page for Google or GitHub.
    const { error } = await createClient().auth.signInWithOAuth({
      provider,
      options: { redirectTo: redirectTo.toString() },
    })
    if (error) {
      setPending(null)
      setFailed(true)
    }
  }

  return (
    <div className="flex flex-col gap-3">
      {providers.map(({ id, label }) => (
        <Button
          key={id}
          variant="outline"
          size="lg"
          disabled={pending !== null}
          onClick={() => signIn(id)}
        >
          {pending === id && (
            <LoaderCircle className="animate-spin" aria-hidden />
          )}
          {label}
        </Button>
      ))}
      {failed && (
        <p role="alert" className="text-sm text-error">
          Signing in didn&apos;t start. Please try again.
        </p>
      )}
    </div>
  )
}
