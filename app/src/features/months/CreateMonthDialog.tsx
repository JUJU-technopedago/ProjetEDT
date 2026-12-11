import { type FormEvent, useId, useState } from 'react'
import { useNavigate } from 'react-router'
import { ApiRequestError, isApiError } from '@/api/client'
import { DateField } from '@/components/date-field'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { useSettings } from '@/features/establishment/establishment-api'
import { t } from '@/i18n'
import { formatDate, formatMonth, formatTimeRange, formatWeekday } from '@/lib/format'
import { defaultMonth, monthBounds, monthChoices } from './month-choices'
import { refusalText } from './month-text'
import { type SessionPreview, useCreateMonth, useLoadHolidays, useMonthPreview } from './months-api'

function schedule(session: SessionPreview): string {
  return t('app.pages.months.dialog.schedule', {
    days: session.weekdays.map((day) => formatWeekday(day, 'short')).join(' '),
    hours: formatTimeRange(session.start_minute, session.end_minute),
    weeks: session.session_weeks,
  })
}

type Refusal = { code: string; params: Record<string, unknown> }

function refusalOf(error: unknown): Refusal | null {
  if (!(error instanceof ApiRequestError) || !isApiError(error.body)) return null
  if (error.status !== 422 && error.status !== 409 && error.status !== 404) return null
  return { code: error.body.code, params: error.body.params }
}

function SessionRow({
  session,
  checked,
  start,
  error,
  format,
  bounds,
  onCheck,
  onStart,
}: {
  session: SessionPreview
  checked: boolean
  start: string
  error: string | null
  format: 'DD/MM/YYYY' | 'YYYY/MM/DD'
  bounds: { first: string; last: string }
  onCheck: (checked: boolean) => void
  onStart: (start: string) => void
}) {
  const id = useId()
  const labelId = `${id}-label`
  const startLabelId = `${id}-start`
  const errorId = `${id}-error`
  return (
    <li className="flex flex-col gap-2 rounded-md border p-3" data-testid={`session-${session.course_type_id}`}>
      <label className="flex items-start gap-2">
        <input
          type="checkbox"
          className="mt-1 size-4 accent-primary"
          checked={checked}
          aria-describedby={checked && error ? errorId : undefined}
          onChange={(event) => onCheck(event.target.checked)}
        />
        <span className="flex flex-col">
          <span id={labelId} className="font-medium">
            {session.name}
          </span>
          <span className="typo-label text-muted-foreground">{schedule(session)}</span>
        </span>
      </label>
      {checked && (
        <div className="flex flex-wrap items-start gap-x-6 gap-y-2 pl-6">
          <div className="flex flex-col gap-1">
            <span id={startLabelId} className="typo-label">
              <span aria-hidden="true">{t('app.pages.months.dialog.startLabel')}</span>
              <span className="sr-only">{t('app.pages.months.dialog.start', { name: session.name })}</span>
            </span>
            <DateField
              id={`${id}-date`}
              value={start}
              onChange={onStart}
              format={format}
              min={bounds.first}
              max={bounds.last}
              aria-labelledby={startLabelId}
            />
          </div>
          <div className="flex flex-col gap-1">
            <span className="typo-label">{t('app.pages.months.dialog.end')}</span>
            {/* Lecture seule : déduite par le serveur de la durée de session. */}
            <output className="flex h-9 items-center" aria-label={t('app.pages.months.dialog.endValue', { date: formatDate(session.end_date, { year: true }) })}>
              {formatDate(session.end_date)}
            </output>
          </div>
          {error && (
            <p id={errorId} role="alert" className="w-full typo-label text-destructive">
              {error}
            </p>
          )}
        </div>
      )}
    </li>
  )
}

/**
 * Dialogue « Créer un mois » : un mois civil (du mois précédent au mois courant + 12, les
 * mois existants grisés « Déjà créé ») et une case par type de cours. Pour chaque type
 * coché, la date de début (par défaut le premier jour prévu du mois, modifiable dans le
 * mois) et la date de fin en lecture seule viennent du serveur (`/preview`), relu à chaque
 * changement ; une session hors du mois est signalée sur sa ligne avant la validation.
 */
export function CreateMonthDialog({
  establishmentId,
  open,
  onOpenChange,
  created,
  today,
}: {
  establishmentId: number
  open: boolean
  onOpenChange: (open: boolean) => void
  created: ReadonlySet<string>
  today: string
}) {
  const choices = monthChoices(today)
  const [month, setMonth] = useState(() => defaultMonth(today, created) ?? '')
  const [checked, setChecked] = useState<ReadonlySet<number>>(new Set())
  // Dates de début saisies (`''` : saisie incomplète) ; absentes : début par défaut.
  const [starts, setStarts] = useState<Record<number, string>>({})
  const [manual, setManual] = useState(false)
  const [refusal, setRefusal] = useState<Refusal | null>(null)
  const settings = useSettings(establishmentId)
  const format = settings.data?.date_input_format ?? 'DD/MM/YYYY'
  const validStarts = Object.fromEntries(Object.entries(starts).filter(([, start]) => start !== ''))
  const preview = useMonthPreview(establishmentId, month, validStarts, open && month !== '')
  const create = useCreateMonth(establishmentId)
  const loadHolidays = useLoadHolidays(establishmentId)
  const navigate = useNavigate()
  const monthId = useId()

  const data = preview.data?.month === month ? preview.data : undefined
  const sessions = data?.sessions ?? []
  const bounds = month ? monthBounds(month) : { first: '', last: '' }
  const holidays = data?.holidays
  const holidaysBlocked = holidays !== undefined && !holidays.loaded && !manual
  const selected = sessions.filter((session) => checked.has(session.course_type_id))
  const incomplete = selected.some((session) => starts[session.course_type_id] === '')
  const outOfMonth = selected.some((session) => session.error !== null)
  const canSubmit =
    data !== undefined &&
    !data.exists &&
    selected.length > 0 &&
    !incomplete &&
    !outOfMonth &&
    !holidaysBlocked &&
    !preview.isFetching &&
    !create.isPending

  function changeMonth(value: string) {
    setMonth(value)
    setStarts({})
    setRefusal(null)
  }

  function rowError(session: SessionPreview): string | null {
    if (session.error) return refusalText(session.error.code, session.error.params)
    if (refusal?.code === 'SESSION_HORS_MOIS' && refusal.params.course_type === session.name) {
      return refusalText(refusal.code, refusal.params)
    }
    return null
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!canSubmit) return
    setRefusal(null)
    create.mutate(
      {
        month,
        sessions: selected.map((session) => ({
          course_type_id: session.course_type_id,
          start_date: starts[session.course_type_id] || null,
        })),
        manual_holidays: manual,
      },
      {
        onSuccess: (createdMonth) => {
          onOpenChange(false)
          navigate(`/e/${establishmentId}/mois/${createdMonth.month}?onglet=groupes`)
        },
        onError: (error) => {
          const found = refusalOf(error)
          setRefusal(found)
          // État des jours fériés ou des sessions changé entre-temps : l'aperçu est relu.
          if (found) void preview.refetch()
        },
      },
    )
  }

  // 404 : un type de cours coché a disparu depuis l'aperçu (relu ci-dessus).
  const globalRefusal = !refusal || refusal.code === 'SESSION_HORS_MOIS'
    ? null
    : refusal.code === 'RESSOURCE_INTROUVABLE'
      ? t('app.pages.months.dialog.courseTypeGone')
      : refusalText(refusal.code, refusal.params)
  const previewFailed = data === undefined && preview.isError

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <form onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate>
          <DialogHeader>
            <DialogTitle>{t('app.pages.months.dialog.title')}</DialogTitle>
            <DialogDescription>{t('app.pages.months.dialog.description')}</DialogDescription>
          </DialogHeader>

          <div className="flex flex-col gap-1">
            <label htmlFor={monthId} className="typo-label">
              {t('app.pages.months.dialog.month')}
            </label>
            <select
              id={monthId}
              value={month}
              onChange={(event) => changeMonth(event.target.value)}
              className="h-9 w-fit rounded-md border bg-background px-3 shadow-xs"
            >
              {month === '' && <option value="" disabled />}
              {choices.map((choice) => (
                <option key={choice} value={choice} disabled={created.has(choice)}>
                  {created.has(choice)
                    ? `${formatMonth(choice)} · ${t('app.pages.months.dialog.alreadyCreated')}`
                    : formatMonth(choice)}
                </option>
              ))}
            </select>
          </div>

          <fieldset className="flex flex-col gap-2">
            <legend className="mb-1 typo-label">{t('app.pages.months.dialog.sessions')}</legend>
            {previewFailed && (
              <div role="alert" className="flex flex-wrap items-center gap-2">
                <p className="text-destructive">{t('app.pages.months.dialog.previewFailed')}</p>
                <Button type="button" size="sm" onClick={() => void preview.refetch()}>
                  {t('app.pages.months.dialog.retry')}
                </Button>
              </div>
            )}
            {data === undefined && !previewFailed && month !== '' && (
              <p role="status" aria-live="polite" className="text-muted-foreground">
                {t('app.pages.months.dialog.loading')}
              </p>
            )}
            {data?.exists && (
              <p role="alert" className="text-destructive">
                {t('app.pages.months.dialog.exists')}
              </p>
            )}
            {data !== undefined && sessions.length === 0 && (
              <p className="text-muted-foreground">{t('app.pages.months.dialog.noCourseType')}</p>
            )}
            <ul className="flex flex-col gap-2">
              {sessions.map((session) => (
                <SessionRow
                  key={`${month}-${session.course_type_id}`}
                  session={session}
                  checked={checked.has(session.course_type_id)}
                  start={starts[session.course_type_id] ?? session.start_date}
                  error={rowError(session)}
                  format={format}
                  bounds={bounds}
                  onCheck={(value) => {
                    setRefusal(null)
                    setChecked((current) => {
                      const next = new Set(current)
                      if (value) next.add(session.course_type_id)
                      else next.delete(session.course_type_id)
                      return next
                    })
                  }}
                  onStart={(value) => {
                    setRefusal(null)
                    setStarts((current) => ({ ...current, [session.course_type_id]: value }))
                  }}
                />
              ))}
            </ul>
            {data !== undefined && sessions.length > 0 && selected.length === 0 && (
              <p className="typo-label text-muted-foreground">{t('app.pages.months.dialog.noSession')}</p>
            )}
          </fieldset>

          {/* Toujours présent : l'apparition du bloc est annoncée aux lecteurs d'écran. */}
          <div aria-live="polite">
          {holidays && !holidays.loaded && (
            <div role="group" aria-labelledby={`${monthId}-holidays`} className="flex flex-col gap-2 rounded-md border border-status-warning bg-status-warning-surface p-3">
              <p id={`${monthId}-holidays`} className="text-status-warning">
                {holidays.country_set
                  ? t('app.pages.months.dialog.holidaysMissing', { year: holidays.year })
                  : t('app.pages.months.dialog.holidaysNoCountry', { year: holidays.year })}
              </p>
              {holidays.country_set && (
                <Button
                  type="button"
                  className="w-fit"
                  disabled={loadHolidays.isPending}
                  onClick={() => loadHolidays.mutate(holidays.year)}
                >
                  {loadHolidays.isPending
                    ? t('app.pages.months.dialog.loadingHolidays')
                    : t('app.pages.months.dialog.loadHolidays', { year: holidays.year })}
                </Button>
              )}
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  className="size-4 accent-primary"
                  checked={manual}
                  onChange={(event) => setManual(event.target.checked)}
                />
                {t('app.pages.months.dialog.manualHolidays')}
              </label>
            </div>
          )}
          </div>

          {globalRefusal && (
            <p role="alert" className="text-destructive">
              {globalRefusal}
            </p>
          )}

          <DialogFooter>
            <Button type="button" onClick={() => onOpenChange(false)}>
              {t('app.pages.months.dialog.cancel')}
            </Button>
            <Button type="submit" variant="primary" disabled={!canSubmit}>
              {create.isPending ? t('app.pages.months.dialog.submitting') : t('app.pages.months.dialog.submit')}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}
