"use client"

import * as React from "react"
import { ThemeProvider as NextThemesProvider } from "next-themes"

// The theme script must run in the server's HTML, before the page is drawn.
// If React re-creates it in the browser (as on some "not found" pages), it can't
// run and React warns about it, so there we mark it as plain data instead.
const scriptProps = {
  type: typeof window === "undefined" ? "text/javascript" : "application/json",
}

export function ThemeProvider({
  children,
  ...props
}: React.ComponentProps<typeof NextThemesProvider>) {
  return (
    <NextThemesProvider
      attribute="class"
      defaultTheme="system"
      enableSystem
      disableTransitionOnChange
      scriptProps={scriptProps}
      {...props}
    >
      {children}
    </NextThemesProvider>
  )
}
