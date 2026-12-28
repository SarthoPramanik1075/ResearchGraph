"use client"

import { createContext, useContext } from "react"

/**
 * Where a project's screens live, and whether they may change it. A signed-in owner's
 * project is at /projects/<id> and editable (the default, no provider needed). The
 * public demo wraps the same screens in a read-only scope at /demo.
 */
export type Scope = { base: string; readOnly: boolean }

const ScopeContext = createContext<Scope | null>(null)

export function ProjectScope({
  base,
  readOnly,
  children,
}: Scope & { children: React.ReactNode }) {
  return (
    <ScopeContext.Provider value={{ base, readOnly }}>
      {children}
    </ScopeContext.Provider>
  )
}

export function useScope(projectId: string): Scope {
  return (
    useContext(ScopeContext) ?? {
      base: `/projects/${projectId}`,
      readOnly: false,
    }
  )
}
