import { useSyncExternalStore } from "react"

// Below this width (tablets and phones) the sidebar hides behind a menu
// button. Keep it equal to Tailwind's "lg" size, which sidebar.tsx uses.
const QUERY = "(max-width: 1023px)"

function subscribe(onChange: () => void) {
  const mediaQuery = window.matchMedia(QUERY)
  mediaQuery.addEventListener("change", onChange)
  return () => mediaQuery.removeEventListener("change", onChange)
}

export function useIsMobile() {
  return useSyncExternalStore(
    subscribe,
    () => window.matchMedia(QUERY).matches,
    () => false // The server doesn't know the screen size.
  )
}
