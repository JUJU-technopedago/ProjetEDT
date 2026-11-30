import { EmptyState } from '@/features/shell/EmptyState'
import { PageTitle } from '@/features/shell/PageTitle'
import { t } from '@/i18n'

/** « Mois de planification » : la liste et la création des mois arrivent avec leurs stories. */
export function MonthsPage() {
  return (
    <>
      <PageTitle>{t('app.pages.months.title')}</PageTitle>
      <EmptyState>{t('app.pages.months.empty')}</EmptyState>
    </>
  )
}
