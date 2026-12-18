import type { Metadata } from "next"
import { Wrench } from "lucide-react"

import { PageContainer } from "@/components/layout/page-container"
import { EmptyState } from "@/components/states/empty-state"

export const metadata: Metadata = { title: "Tools Directory" }

export default function ToolsPage() {
  return (
    <PageContainer title="Tools Directory">
      <EmptyState
        icon={Wrench}
        title="The directory is coming soon"
        description="It will list research tools you can filter by category, price and AI features."
      />
    </PageContainer>
  )
}
