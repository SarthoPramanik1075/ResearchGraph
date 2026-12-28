import Link from "next/link"

import { ThemeToggle } from "@/components/theme-toggle"
import { Button } from "@/components/ui/button"
import { createClient } from "@/lib/supabase/server"

// Pages anyone can open without an account: the landing page and the Tools Directory.
export default async function PublicLayout({
  children,
}: {
  children: React.ReactNode
}) {
  const supabase = await createClient()
  const { data } = await supabase.auth.getClaims()
  const signedIn = Boolean(data?.claims)

  return (
    <div className="flex min-h-svh flex-col">
      <header className="sticky top-0 z-10 border-b bg-background/90 backdrop-blur-sm">
        <div className="mx-auto flex h-14 max-w-[88rem] items-center gap-2 px-6 lg:px-10">
          <Link href="/" className="mr-auto text-lg font-semibold">
            ResearchGraph
          </Link>
          <Button asChild variant="ghost">
            <Link href="/tools">Tools</Link>
          </Button>
          <ThemeToggle />
          {signedIn ? (
            <Button asChild>
              <Link href="/projects">Your projects</Link>
            </Button>
          ) : (
            <>
              <Button asChild variant="ghost">
                <Link href="/login">Log in</Link>
              </Button>
              <Button asChild>
                <Link href="/login">Sign up</Link>
              </Button>
            </>
          )}
        </div>
      </header>
      <main className="flex-1">{children}</main>
      <footer className="border-t">
        <div className="mx-auto flex max-w-[88rem] flex-wrap items-center gap-x-6 gap-y-2 px-6 py-6 text-sm text-muted-foreground lg:px-10">
          <span>ResearchGraph</span>
          <Link href="/tools" className="hover:text-foreground">
            Tools Directory
          </Link>
          <a
            href="https://github.com/SarthoPramanik1075/ResearchGraph"
            className="hover:text-foreground"
          >
            Source code (AGPL-3.0)
          </a>
        </div>
      </footer>
    </div>
  )
}
