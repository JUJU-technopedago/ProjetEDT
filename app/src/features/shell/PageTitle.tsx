import { useEffect } from 'react'
import { t } from '@/i18n'

/**
 * Titre `<h1>` d'une page de la coquille, en typographie `page-title` ; il nomme aussi
 * l'onglet du navigateur (« <page> · Emploi du temps », WCAG 2.4.2).
 */
export function PageTitle({ children }: { children: string }) {
  useEffect(() => {
    document.title = t('app.shell.documentTitle', { page: children, app: t('app.title') })
  }, [children])
  return <h1 className="mb-4 typo-page-title">{children}</h1>
}
