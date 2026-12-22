"use client"

import { LogOut } from "lucide-react"
import { useRouter } from "next/navigation"

import { DropdownMenuItem } from "@/components/ui/dropdown-menu"
import { createClient } from "@/lib/supabase/client"

export function SignOutItem() {
  const router = useRouter()

  async function signOut() {
    await createClient().auth.signOut()
    router.replace("/login")
    // Drops pages the browser kept from while you were signed in.
    router.refresh()
  }

  return (
    <DropdownMenuItem onSelect={signOut}>
      <LogOut aria-hidden /> Sign out
    </DropdownMenuItem>
  )
}
