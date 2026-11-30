import { EmptyState } from '@/features/shell/EmptyState'
import { PageTitle } from '@/features/shell/PageTitle'
import { t } from '@/i18n'

/** « Établissement » : les onglets de configuration arrivent avec l'epic 2. */
export function EstablishmentPage() {
  return (
    <>
      <PageTitle>{t('app.pages.establishment.title')}</PageTitle>
      <EmptyState>{t('app.pages.establishment.empty')}</EmptyState>
    </>
  )
}
