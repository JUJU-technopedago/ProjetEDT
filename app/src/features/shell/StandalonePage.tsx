import type { ReactNode } from 'react'

/** Page hors coquille d'établissement (choix de l'établissement, établissement introuvable). */
export function StandalonePage({ children }: { children: ReactNode }) {
  return (
    <main id="contenu" tabIndex={-1} className="mx-auto max-w-xl p-page-gutter outline-none">
      {children}
    </main>
  )
}
