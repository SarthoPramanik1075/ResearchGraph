import { notFound } from "next/navigation"

// Pages under /dev are for checking the design while building.
export default function DevLayout({ children }: { children: React.ReactNode }) {
  if (process.env.NODE_ENV === "production") notFound()
  return children
}
