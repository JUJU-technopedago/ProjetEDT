import type { ReactNode } from 'react'

/** État vide rédigé d'une page : une phrase, sans action (les actions arrivent avec leurs stories). */
export function EmptyState({ children }: { children: ReactNode }) {
  return <p className="text-muted-foreground">{children}</p>
}
