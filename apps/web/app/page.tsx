import { ThemeToggle } from "@/components/theme-toggle"

export default function HomePage() {
  return (
    <main className="mx-auto max-w-3xl p-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">ResearchGraph</h1>
        <ThemeToggle />
      </div>
      <p className="mt-4 text-muted-foreground">
        Setup in progress. The app layout comes next.
      </p>
    </main>
  )
}
