import type { ReactNode } from 'react'
import { t } from '@/i18n'
import { type Establishment, useEstablishments } from './establishments'

/** N'affiche son contenu qu'une fois la liste des établissements du compte connue. */
export function EstablishmentsGate({
  children,
}: {
  children: (establishments: Establishment[]) => ReactNode
}) {
  const establishments = useEstablishments()
  // Liste en cache : un échec de rafraîchissement en arrière-plan ne masque pas la page.
  if (establishments.data) return children(establishments.data)
  if (establishments.isPending) {
    return (
      <p role="status" aria-live="polite" className="p-6">
        {t('app.establishments.loading')}
      </p>
    )
  }
  return (
    <p role="alert" className="p-6">
      {t('app.establishments.unavailable')}
    </p>
  )
}
