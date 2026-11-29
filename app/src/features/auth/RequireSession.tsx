import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'
import { t } from '../../i18n'
import { loginUrl } from './next'
import { SessionError, useSession } from './session'

/** Garde de session : n'affiche son contenu qu'avec une session valide. */
export function RequireSession({ children }: { children: ReactNode }) {
  const location = useLocation()
  const session = useSession()

  const unauthenticated =
    session.isError && session.error instanceof SessionError && session.error.status === 401
  // Session en cache : un échec de rafraîchissement en arrière-plan (hors 401) ne masque pas l'application.
  if (session.data && !unauthenticated) return children

  if (session.isPending) {
    return (
      <p role="status" aria-live="polite" className="p-6">
        {t('app.auth.checkingSession')}
      </p>
    )
  }
  if (unauthenticated) {
    const here = `${location.pathname}${location.search}${location.hash}`
    return <Navigate to={loginUrl(here)} replace />
  }
  return (
    <p role="alert" className="p-6">
      {t('app.auth.sessionUnavailable')}
    </p>
  )
}
