import { PlusIcon } from 'lucide-react'
import { useId, useState } from 'react'
import { Link, useParams } from 'react-router'
import { Button } from '@/components/ui/button'
import { EmptyState } from '@/features/shell/EmptyState'
import { PageTitle } from '@/features/shell/PageTitle'
import { t } from '@/i18n'
import { formatMonth, todayIso } from '@/lib/format'
import { CreateMonthDialog } from './CreateMonthDialog'
import { MonthStatusPill } from './MonthStatusPill'
import { createBlockedText } from './month-text'
import { useMonths } from './months-api'

/**
 * « Mois de planification » : la liste des mois (du plus récent au plus ancien, statut
 * calculé par le serveur) et « Créer un mois », désactivé avec sa raison tant qu'il manque
 * une salle, un type de cours ou un professeur actif.
 */
export function MonthsPage() {
  const establishmentId = Number(useParams().establishmentId)
  const months = useMonths(establishmentId)
  const [open, setOpen] = useState(false)
  const reasonId = useId()

  const blocked = months.data?.create_blocked ?? null
  const disabled = !months.data || blocked !== null
  const list = months.data?.months ?? []

  return (
    <>
      <PageTitle>{t('app.pages.months.title')}</PageTitle>
      <div className="mb-6 flex flex-col gap-2">
        <Button
          variant="primary"
          className="w-fit"
          disabled={disabled}
          aria-describedby={blocked ? reasonId : undefined}
          onClick={() => setOpen(true)}
        >
          <PlusIcon aria-hidden="true" />
          {t('app.pages.months.create')}
        </Button>
        {blocked && (
          <p id={reasonId} className="text-muted-foreground">
            {createBlockedText(blocked.missing)}{' '}
            <Link
              to={`/e/${establishmentId}/etablissement`}
              className="text-primary underline underline-offset-4"
            >
              {t('app.pages.months.completeEstablishment')}
            </Link>
          </p>
        )}
      </div>

      {months.isError && <p role="alert">{t('app.pages.months.unavailable')}</p>}
      {months.isPending && (
        <p role="status" aria-live="polite">
          {t('app.pages.months.loading')}
        </p>
      )}
      {months.data && list.length === 0 && (
        <div className="flex flex-col items-start gap-1">
          <EmptyState>{t('app.pages.months.empty')}</EmptyState>
          {!blocked && (
            <Button variant="link" className="h-auto p-0" onClick={() => setOpen(true)}>
              {t('app.pages.months.emptyCreate')}
            </Button>
          )}
        </div>
      )}
      {list.length > 0 && (
        <ul aria-label={t('app.pages.months.listLabel')} className="flex flex-col divide-y rounded-md border">
          {list.map((item) => (
            <li key={item.month}>
              <Link
                to={`/e/${establishmentId}/mois/${item.month}?onglet=groupes`}
                className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 hover:bg-accent"
              >
                <span className="font-medium first-letter:uppercase">{formatMonth(item.month)}</span>
                <MonthStatusPill status={item.status} />
                <span className="text-muted-foreground">
                  {t('app.pages.months.sessionCount', { count: item.session_count })}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}

      {open && (
        <CreateMonthDialog
          establishmentId={establishmentId}
          open={open}
          onOpenChange={setOpen}
          created={new Set(list.map((item) => item.month))}
          today={todayIso()}
        />
      )}
    </>
  )
}
