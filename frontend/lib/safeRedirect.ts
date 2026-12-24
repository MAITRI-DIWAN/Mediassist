/** Where to go after signing in. Only same-site paths are allowed, so a crafted `?next=https://evil.example` link
 *  (or `//evil.example`) can never send someone to another site. */
export function safeNext(next: string | null | undefined): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) return "/";
  return next;
}

export const loginHref = (next?: string) => (next && next !== "/" ? `/login?next=${encodeURIComponent(next)}` : "/login");
export const registerHref = (next?: string) => (next && next !== "/" ? `/register?next=${encodeURIComponent(next)}` : "/register");
