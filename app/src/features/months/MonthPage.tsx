import { useId } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { ApiRequestError } from '@/api/client'
import { Button } from '@/components/ui/button'
import { TabsContent } from '@/components/ui/tabs'
import { codeText } from '@/features/establishment/establishment-api'
import { type StatusTab, StatusTabs } from '@/features/establishment/StatusTabs'
import { PageTitle } from '@/features/shell/PageTitle'
import { t } from '@/i18n'
import { formatDate, formatMonth, formatTimeRange, formatWeekday } from '@/lib/format'
import { MonthStatusPill } from './MonthStatusPill'
import { type MonthSession, type MonthTabName, type PlanningMonth, useMonth } from './months-api'

const TABS: readonly MonthTabName[] = ['groupes', 'professeurs-du-mois', 'feries-et-rattrapages', 'planning']
const DEFAULT_TAB: MonthTabName = 'groupes'
const TAB_PARAM = 'onglet'
const MONTH = /^\d{4}-(0[1-9]|1[0-2])$/

function isTab(value: string | null): value is MonthTabName {
  return value !== null && (TABS as readonly string[]).includes(value)
}

const TAB_LABELS: Record<MonthTabName, string> = {
  groupes: 'app.pages.months.page.tabs.groupes',
  'professeurs-du-mois': 'app.pages.months.page.tabs.professeurs-du-mois',
  'feries-et-rattrapages': 'app.pages.months.page.tabs.feries-et-rattrapages',
  planning: 'app.pages.months.page.tabs.planning',
}

const tabLabel = (tab: MonthTabName) => t(TAB_LABELS[tab])

const capitalized = (text: string) => text.charAt(0).toLocaleUpperCase('fr-FR') + text.slice(1)

function SessionItem({ session, month }: { session: MonthSession; month: string }) {
  return (
    <li className="flex flex-col gap-1 rounded-md border p-3">
      <span className="font-medium">
        {t('app.pages.months.page.sessionName', { name: session.name, month: formatMonth(month) })}
      </span>
      <span>
        {t('app.pages.months.page.sessionDates', {
          start: formatDate(session.start_date),
          end: formatDate(session.end_date),
        })}
      </span>
      <span className="text-muted-foreground">
        {session.weekdays.map((day) => formatWeekday(day, 'short')).join(' ')} ·{' '}
        {formatTimeRange(session.start_minute, session.end_minute)}
      </span>
    </li>
  )
}

function Header({ data, establishmentId }: { data: PlanningMonth; establishmentId: number }) {
  const blocked = data.generate_blocked
  const reasonId = useId()
  return (
    <div className="mb-6 flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <MonthStatusPill status={data.status} />
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <Button variant="primary" disabled={blocked !== null} aria-describedby={blocked ? reasonId : undefined}>
          {t('app.pages.months.page.generate')}
        </Button>
        {blocked && (
          <p id={reasonId} className="text-muted-foreground">
            {codeText(blocked.code, blocked.params)}{' '}
            <Link
              to={`/e/${establishmentId}/mois/${data.month}?${TAB_PARAM}=${blocked.tab}`}
              className="text-primary underline underline-offset-4"
            >
              {t('app.pages.months.page.complete', { tab: tabLabel(blocked.tab) })}
            </Link>
          </p>
        )}
      </div>
    </div>
  )
}

/**
 * Page d'un mois (`/e/{id}/mois/AAAA-MM?onglet=…`) : en-tête (nom, statut calculé par le
 * serveur, « Générer le planning » désactivé avec sa raison et un lien vers l'onglet à
 * compléter) et quatre onglets Groupes · Professeurs du mois · Fériés et rattrapages ·
 * Planning, dont l'état et le résumé viennent du serveur. « Groupes » par défaut.
 */
export function MonthPage() {
  const params = useParams()
  const establishmentId = Number(params.establishmentId)
  const month = params.month ?? ''
  const valid = MONTH.test(month)
  const query = useMonth(establishmentId, month, valid)
  const [searchParams, setSearchParams] = useSearchParams()
  const requested = searchParams.get(TAB_PARAM)
  const current: MonthTabName = isTab(requested) ? requested : DEFAULT_TAB

  const notFound = !valid || (query.error instanceof ApiRequestError && query.error.status === 404)
  if (notFound) {
    return (
      <>
        <PageTitle>{t('app.pages.notFound.title')}</PageTitle>
        <p className="mb-2">{t('app.pages.months.page.notFound')}</p>
        <Link to={`/e/${establishmentId}/mois`} className="text-primary underline underline-offset-4">
          {t('app.pages.months.page.back')}
        </Link>
      </>
    )
  }

  const title = capitalized(formatMonth(month))
  const data = query.data

  const tabs: StatusTab[] = TABS.map((tab) => {
    const status = data?.tabs.find((s) => s.tab === tab)
    return {
      value: tab,
      label: tabLabel(tab),
      state: status?.state,
      summary: status ? codeText(status.summary.code, status.summary.params) : undefined,
    }
  })
  const summaryOf = (tab: MonthTabName) => tabs.find((item) => item.value === tab)?.summary

  function handleTabChange(value: string) {
    setSearchParams(
      (current) => {
        const next = new URLSearchParams(current)
        next.set(TAB_PARAM, value)
        return next
      },
      { preventScrollReset: true },
    )
  }

  return (
    <>
      <PageTitle>{title}</PageTitle>
      {query.isError && <p role="alert">{t('app.pages.months.page.unavailable')}</p>}
      {query.isPending && (
        <p role="status" aria-live="polite">
          {t('app.pages.months.page.loading')}
        </p>
      )}
      {data && (
        <>
          <Header data={data} establishmentId={establishmentId} />
          <StatusTabs tabs={tabs} value={current} onValueChange={handleTabChange} label={t('app.pages.months.page.tabsLabel')}>
            <TabsContent value="groupes" className="flex flex-col gap-3">
              <ul aria-label={t('app.pages.months.page.sessionsLabel')} className="flex flex-col gap-2">
                {data.sessions.map((session) => (
                  <SessionItem key={session.id} session={session} month={data.month} />
                ))}
              </ul>
              <p className="text-muted-foreground">{t('app.pages.months.page.noGroups')}</p>
            </TabsContent>
            <TabsContent value="professeurs-du-mois">
              <p>{summaryOf('professeurs-du-mois')}</p>
            </TabsContent>
            <TabsContent value="feries-et-rattrapages" className="flex flex-col gap-2">
              <p>{summaryOf('feries-et-rattrapages')}</p>
              {data.manual_holidays && <p className="text-muted-foreground">{t('app.pages.months.page.manualHolidays')}</p>}
            </TabsContent>
            <TabsContent value="planning">
              <p>{summaryOf('planning')}</p>
            </TabsContent>
          </StatusTabs>
        </>
      )}
    </>
  )
}
