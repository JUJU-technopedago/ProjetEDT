import { Link } from 'react-router'
import { t } from '@/i18n'
import { PageTitle } from './PageTitle'

/**
 * Page « introuvable » : route inconnue, dans la coquille d'un établissement (retour à ses
 * mois de planification) ou hors établissement (retour à `/`, qui résout l'établissement).
 */
export function NotFoundPage({ backTo = '/' }: { backTo?: string }) {
  return (
    <>
      <PageTitle>{t('app.pages.notFound.title')}</PageTitle>
      <p className="mb-2">{t('app.pages.notFound.body')}</p>
      <Link to={backTo} className="text-primary underline underline-offset-4">
        {t('app.pages.notFound.back')}
      </Link>
    </>
  )
}
