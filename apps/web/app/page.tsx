import { redirect } from "next/navigation"

// "/" is kept free for the landing page (Phase 6).
export default function RootPage() {
  redirect("/projects")
}
