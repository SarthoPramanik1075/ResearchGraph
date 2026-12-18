import type { Metadata } from "next"
import { Settings } from "lucide-react"

import { PageContainer } from "@/components/layout/page-container"
import { EmptyState } from "@/components/states/empty-state"

export const metadata: Metadata = { title: "Settings" }

export default function SettingsPage() {
  return (
    <PageContainer title="Settings">
      <EmptyState
        icon={Settings}
        title="Settings are coming soon"
        description="You will manage your profile, usage and account here."
      />
    </PageContainer>
  )
}
