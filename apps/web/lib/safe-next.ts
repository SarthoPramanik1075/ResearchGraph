/**
 * Where to go after signing in. Only a path on this site is accepted, so a link
 * such as /login?next=https://evil.example can't send people elsewhere.
 */
export function safeNext(next: string | null | undefined): string {
  if (
    !next ||
    !next.startsWith("/") ||
    next.startsWith("//") ||
    next.includes("\\")
  ) {
    return "/projects"
  }
  return next
}
