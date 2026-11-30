import { Link } from 'react-router'
import { t } from '@/i18n'
import { PageTitle } from './PageTitle'

/** Route protégée inconnue : page « introuvable » dans la coquille. */
export function NotFoundPage() {
  return (
    <>
      <PageTitle>{t('app.pages.notFound.title')}</PageTitle>
      <p className="mb-2">{t('app.pages.notFound.body')}</p>
      <Link to="/mois" className="text-primary underline underline-offset-4">
        {t('app.pages.notFound.back')}
      </Link>
    </>
  )
}
