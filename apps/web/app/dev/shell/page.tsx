import { redirect } from "next/navigation"

// Shows the project tabs while no real project exists yet.
export default function ShellPreviewPage() {
  redirect("/projects/preview/papers")
}
