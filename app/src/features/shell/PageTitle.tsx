import { useEffect, useRef } from 'react'
import { useLocation } from 'react-router'
import { t } from '@/i18n'
import { enterPage } from './page-focus'

/**
 * Titre `<h1>` d'une page, en typographie `page-title` ; il nomme aussi l'onglet du
 * navigateur (« <page> · Emploi du temps », WCAG 2.4.2). À chaque navigation entre pages
 * (pas au premier chargement), le focus est posé sur ce titre.
 */
export function PageTitle({ children }: { children: string }) {
  const ref = useRef<HTMLHeadingElement>(null)
  const { pathname } = useLocation()

  useEffect(() => {
    document.title = t('app.shell.documentTitle', { page: children, app: t('app.title') })
  }, [children])

  useEffect(() => {
    if (enterPage(pathname)) ref.current?.focus()
  }, [pathname])

  return (
    <h1 ref={ref} tabIndex={-1} className="mb-4 typo-page-title outline-none">
      {children}
    </h1>
  )
}
