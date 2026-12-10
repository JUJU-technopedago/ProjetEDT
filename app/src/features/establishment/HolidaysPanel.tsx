import { BriefcaseBusinessIcon, CalendarClockIcon, EllipsisIcon, TriangleAlertIcon } from 'lucide-react'
import { type FormEvent, type ReactNode, useId, useState } from 'react'
import { toast } from 'sonner'
import { ApiRequestError, isApiError } from '@/api/client'
import { DateField } from '@/components/date-field'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Input } from '@/components/ui/input'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { EmptyState } from '@/features/shell/EmptyState'
import { t } from '@/i18n'
import { type DateInputFormat, invalidDateText } from '@/lib/date-input'
import { formatDate, formatDayMonthYear, formatShortDate } from '@/lib/format'
import { type FieldError, codeText, fieldError, useSettings } from './establishment-api'
import { type DeletedHoliday, type Holiday, type HolidayYear, useHolidayMutations, useHolidays } from './holidays-api'
import { toastRefusal } from './teachers-api'

/** Année en cours, la précédente et les deux suivantes. */
function yearChoices(current: number): number[] {
  return [current - 1, current, current + 1, current + 2]
}

/** Nom affiché : un jour travaillé sans nom s'affiche « Jour travaillé ». */
function displayName(holiday: { name: string; kind: Holiday['kind'] }): string {
  return holiday.name || (holiday.kind === 'workday' ? t('app.pages.establishment.holidays.workday') : '')
}

/** Badge « Jour travaillé » : couleur, icône et libellé (jamais la couleur seule). */
function WorkdayBadge() {
  return (
    <Badge variant="outline" className="border-status-info text-status-info">
      <BriefcaseBusinessIcon aria-hidden="true" />
      {t('app.pages.establishment.holidays.workday')}
    </Badge>
  )
}

/** Nom d'une ligne : le nom, et le badge d'un jour travaillé nommé (sans nom, le libellé suffit). */
function NameCell({ holiday }: { holiday: { name: string; kind: Holiday['kind'] } }) {
  if (holiday.kind !== 'workday') return <>{holiday.name}</>
  return holiday.name ? (
    <>
      {holiday.name}
      <WorkdayBadge />
    </>
  ) : (
    <WorkdayBadge />
  )
}

/** Origine d'une date : « Source officielle » (ou « python-holidays »), « Ajouté à la main », mention « Corrigé ». */
function originText(holiday: Holiday, data: HolidayYear): string {
  const origin =
    holiday.origin === 'manual'
      ? t('app.pages.establishment.holidays.originManual')
      : data.load.official
        ? t('app.pages.establishment.holidays.originOfficial')
        : t('app.pages.establishment.holidays.originFallback')
  return holiday.corrected ? `${origin} · ${t('app.pages.establishment.holidays.corrected')}` : origin
}

/** Ligne grisée d'une date de la source supprimée : « Supprimé », et « Rétablir ». */
function DeletedRow({ holiday, onRestore, pending }: { holiday: DeletedHoliday; onRestore: () => void; pending: boolean }) {
  return (
    <TableRow className="text-muted-foreground">
      <TableCell className="tabular-nums whitespace-nowrap line-through">{formatDate(holiday.date)}</TableCell>
      <TableCell>
        <span className="flex flex-wrap items-center gap-2">
          <span className="line-through">{displayName(holiday)}</span>
          {holiday.kind === 'workday' && holiday.name && <WorkdayBadge />}
        </span>
      </TableCell>
      <TableCell>{t('app.pages.establishment.holidays.deletedTag')}</TableCell>
      <TableCell className="text-right whitespace-nowrap">
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={pending}
          aria-label={t('app.pages.establishment.holidays.restoreLabel', {
            name: displayName(holiday),
            date: formatDate(holiday.date),
          })}
          onClick={onRestore}
        >
          {t('app.pages.establishment.holidays.restore')}
        </Button>
      </TableCell>
    </TableRow>
  )
}

/** Bandeau Attention (jetons d'état `status-warning`) ; une icône et un texte, jamais la couleur seule. */
function WarningBanner({ children, label }: { children: ReactNode; label?: string }) {
  return (
    <section
      aria-label={label}
      role="status"
      className="flex gap-2 rounded-md bg-status-warning-surface px-3 py-2 text-status-warning"
    >
      <TriangleAlertIcon aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
      <div>{children}</div>
    </section>
  )
}

/**
 * « Ajouter un jour férié » : « Jour férié » (nom libre obligatoire) ou « Jour travaillé »
 * (nom facultatif, story 2.10), « Un jour » ou « Une période » (du … au …). Les dates se
 * saisissent dans le format réglé (story 2.11).
 */
function AddHolidayForm({
  establishmentId,
  year,
  dateFormat,
  onDone,
}: {
  establishmentId: number
  year: number
  dateFormat: DateInputFormat
  onDone: () => void
}) {
  const id = useId()
  const { add } = useHolidayMutations(establishmentId)
  const [entryKind, setEntryKind] = useState<Holiday['kind']>('holiday')
  const [period, setPeriod] = useState(false)
  const [start, setStart] = useState(`${year}-01-01`)
  const [end, setEnd] = useState(`${year}-01-01`)
  const [name, setName] = useState('')
  const [error, setError] = useState<FieldError | null>(null)

  function submit(event: FormEvent) {
    event.preventDefault()
    // Date manquante ou mal formée : signalée sous son champ, rien n'est envoyé.
    const missing = !start ? 'start_date' : period && !end ? 'end_date' : null
    if (missing) {
      setError({ field: missing, text: invalidDateText(dateFormat) })
      return
    }
    setError(null)
    add.mutate(
      { start_date: start, end_date: period ? end : null, name, kind: entryKind },
      {
        onSuccess: () => {
          toast(
            t('app.pages.establishment.holidays.added', {
              name: displayName({ name: name.trim(), kind: entryKind }),
            }),
          )
          onDone()
        },
        onError: (failure) => {
          const refused = fieldError(failure)
          if (refused) setError(refused)
          else toastRefusal(failure)
        },
      },
    )
  }

  const errorFor = (field: string) =>
    error && (error.field === field || (field === 'name' && !['start_date', 'end_date'].includes(error.field))) ? (
      <p id={`${id}-${field}-error`} className="typo-label text-destructive">
        {error.text}
      </p>
    ) : null
  const described = (field: string) => (errorFor(field) ? `${id}-${field}-error` : undefined)
  const dateError = (field: 'start_date' | 'end_date') => (error?.field === field ? error.text : null)

  return (
    <form className="flex flex-col gap-3" onSubmit={submit} aria-label={t('app.pages.establishment.holidays.addTitle')}>
      <fieldset className="flex gap-4">
        <legend className="sr-only">{t('app.pages.establishment.holidays.entryKind')}</legend>
        <label className="flex items-center gap-1.5">
          <input
            type="radio"
            name={`${id}-entry-kind`}
            checked={entryKind === 'holiday'}
            onChange={() => setEntryKind('holiday')}
          />
          {t('app.pages.establishment.holidays.kindHoliday')}
        </label>
        <label className="flex items-center gap-1.5">
          <input
            type="radio"
            name={`${id}-entry-kind`}
            checked={entryKind === 'workday'}
            onChange={() => {
              if (error?.field === 'name') setError(null)
              setEntryKind('workday')
            }}
          />
          {t('app.pages.establishment.holidays.kindWorkday')}
        </label>
      </fieldset>
      <fieldset className="flex gap-4">
        <legend className="sr-only">{t('app.pages.establishment.holidays.kind')}</legend>
        <label className="flex items-center gap-1.5">
          <input type="radio" name={`${id}-kind`} checked={!period} onChange={() => setPeriod(false)} />
          {t('app.pages.establishment.holidays.oneDay')}
        </label>
        <label className="flex items-center gap-1.5">
          <input type="radio" name={`${id}-kind`} checked={period} onChange={() => setPeriod(true)} />
          {t('app.pages.establishment.holidays.period')}
        </label>
      </fieldset>
      <div className="flex flex-col gap-1">
        <span id={`${id}-start-label`}>
          {period ? t('app.pages.establishment.holidays.from') : t('app.pages.establishment.holidays.day')}
        </span>
        <DateField
          id={`${id}-start`}
          format={dateFormat}
          value={start}
          onChange={(value) => {
            if (error?.field === 'start_date') setError(null)
            setStart(value)
            // « Au » suit « Du » tant qu'il le précède : la période par défaut n'est jamais inversée.
            if (value && end < value) setEnd(value)
          }}
          error={dateError('start_date')}
          aria-labelledby={`${id}-start-label`}
        />
      </div>
      {period && (
        <div className="flex flex-col gap-1">
          <span id={`${id}-end-label`}>{t('app.pages.establishment.holidays.to')}</span>
          <DateField
            id={`${id}-end`}
            format={dateFormat}
            value={end}
            onChange={(value) => {
              if (error?.field === 'end_date') setError(null)
              setEnd(value)
            }}
            error={dateError('end_date')}
            aria-labelledby={`${id}-end-label`}
          />
        </div>
      )}
      <div className="flex flex-col gap-1">
        <label htmlFor={`${id}-name`}>
          {entryKind === 'workday'
            ? t('app.pages.establishment.holidays.nameOptional')
            : t('app.pages.establishment.holidays.name')}
        </label>
        <Input
          id={`${id}-name`}
          value={name}
          placeholder={
            entryKind === 'workday'
              ? t('app.pages.establishment.holidays.workday')
              : t('app.pages.establishment.holidays.namePlaceholder')
          }
          onChange={(event) => setName(event.target.value)}
          aria-invalid={error?.field === 'name' || undefined}
          aria-describedby={described('name')}
        />
        {errorFor('name')}
      </div>
      <Button type="submit" variant="primary" disabled={add.isPending}>
        {t('app.pages.establishment.holidays.submit')}
      </Button>
    </form>
  )
}

/** Ligne en correction : nom et jour (dans la même année), enregistrés explicitement. */
function EditRow({
  establishmentId,
  holiday,
  year,
  dateFormat,
  onDone,
}: {
  establishmentId: number
  holiday: Holiday
  year: number
  dateFormat: DateInputFormat
  onDone: () => void
}) {
  const id = useId()
  const { update } = useHolidayMutations(establishmentId)
  const [name, setName] = useState(holiday.name)
  const [date, setDate] = useState(holiday.date)
  const [error, setError] = useState<FieldError | null>(null)

  function save(event: FormEvent) {
    event.preventDefault()
    // Date manquante, mal formée ou hors de l'année : signalée sous le champ, rien n'est envoyé.
    if (!date) {
      setError({ field: 'date', text: invalidDateText(dateFormat) })
      return
    }
    setError(null)
    update.mutate(
      { holiday, name, date },
      {
        onSuccess: onDone,
        onError: (failure) => {
          const refused = fieldError(failure)
          if (refused) setError(refused)
          else toastRefusal(failure)
        },
      },
    )
  }

  const dateError = error?.field === 'date' ? error.text : null
  const nameError = error && error.field !== 'date' ? error.text : null
  return (
    <TableRow>
      <TableCell colSpan={4}>
        <form
          className="flex flex-wrap items-start gap-3"
          onSubmit={save}
          onKeyDown={(event) => {
            if (event.key === 'Escape') onDone()
          }}
          aria-label={t('app.pages.establishment.holidays.editLabel', { name: displayName(holiday) })}
        >
          <div className="flex flex-col gap-1">
            <span id={`${id}-date-label`} className="typo-label">
              {t('app.pages.establishment.holidays.date')}
            </span>
            <DateField
              id={`${id}-date`}
              format={dateFormat}
              min={`${year}-01-01`}
              max={`${year}-12-31`}
              value={date}
              onChange={(value) => {
                if (dateError) setError(null)
                setDate(value)
              }}
              error={dateError}
              aria-labelledby={`${id}-date-label`}
            />
          </div>
          <div className="flex min-w-56 flex-1 flex-col gap-1">
            <label htmlFor={`${id}-name`} className="typo-label">
              {holiday.kind === 'workday'
                ? t('app.pages.establishment.holidays.nameOptional')
                : t('app.pages.establishment.holidays.name')}
            </label>
            <Input
              id={`${id}-name`}
              value={name}
              onChange={(event) => setName(event.target.value)}
              aria-invalid={nameError ? true : undefined}
              aria-describedby={nameError ? `${id}-name-error` : undefined}
            />
            {nameError && (
              <p id={`${id}-name-error`} className="typo-label text-destructive">
                {nameError}
              </p>
            )}
          </div>
          <div className="flex gap-2 pt-6">
            <Button type="submit" variant="primary" disabled={update.isPending}>
              {t('app.pages.establishment.holidays.save')}
            </Button>
            <Button type="button" variant="outline" onClick={onDone}>
              {t('app.pages.establishment.holidays.cancel')}
            </Button>
          </div>
        </form>
      </TableCell>
    </TableRow>
  )
}

/**
 * Onglet Jours fériés : sélecteur d'année (l'année en cours par défaut), source et date de
 * consultation, liste effective avec l'origine de chaque date, « Recharger depuis la source »
 * (corrections gardées). Saisie manuelle (« Un jour », « Une période »), suppression et
 * correction ; une date « à confirmer » se confirme ou se décale d'un jour. Les jours
 * travaillés exceptionnels (story 2.10) figurent dans le même tableau, avec le badge « Jour
 * travaillé ». Toutes les règles sont jugées par le serveur.
 */
export function HolidaysPanel({ establishmentId }: { establishmentId: number }) {
  const yearId = useId()
  // Année en cours, lue une fois au montage.
  const [currentYear] = useState(() => new Date().getFullYear())
  const [year, setYear] = useState(currentYear)
  const settings = useSettings(establishmentId)
  const hasCountry = Boolean(settings.data?.country_code)
  // Les jours fériés ne se chargent qu'une fois les réglages lus : le format y est connu.
  const dateFormat = settings.data?.date_input_format ?? 'DD/MM/YYYY'
  const holidays = useHolidays(establishmentId, year, hasCountry)
  const { reload, remove, confirm, shift, revert } = useHolidayMutations(establishmentId)
  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState<string | null>(null)
  const [deleting, setDeleting] = useState<Holiday | null>(null)

  if (settings.data && !hasCountry) {
    return <EmptyState>{t('app.pages.establishment.holidays.noCountry')}</EmptyState>
  }

  const rowKey = (holiday: Holiday) => `${holiday.origin}:${holiday.key}`
  const data = holidays.data

  function shiftBy(holiday: Holiday, days: -1 | 1) {
    shift.mutate({ holiday, days }, { onError: toastRefusal })
  }

  function restore(key: string, name: string, message: 'restored' | 'reverted') {
    revert.mutate(key, {
      onSuccess: () =>
        toast(
          message === 'restored'
            ? t('app.pages.establishment.holidays.restored', { name })
            : t('app.pages.establishment.holidays.reverted', { name }),
        ),
      onError: toastRefusal,
    })
  }

  /** Dates effectives et dates de la source supprimées, mêlées par date. */
  const rows: ({ type: 'effective'; holiday: Holiday } | { type: 'deleted'; holiday: DeletedHoliday })[] = data
    ? [
        ...data.holidays.map((holiday) => ({ type: 'effective' as const, holiday })),
        ...data.deleted.map((holiday) => ({ type: 'deleted' as const, holiday })),
      ].sort((a, b) => a.holiday.date.localeCompare(b.holiday.date))
    : []

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="flex flex-col gap-1">
          <label htmlFor={yearId}>{t('app.pages.establishment.holidays.year')}</label>
          <select
            id={yearId}
            className="h-9 rounded-md border bg-background px-3 tabular-nums"
            value={year}
            onChange={(event) => {
              setEditing(null)
              setYear(Number(event.target.value))
            }}
          >
            {yearChoices(currentYear).map((choice) => (
              <option key={choice} value={choice}>
                {choice}
              </option>
            ))}
          </select>
        </div>
        <Button
          type="button"
          variant="outline"
          disabled={!data || reload.isPending}
          onClick={() =>
            reload.mutate(year, {
              onSuccess: () => toast(t('app.pages.establishment.holidays.reloaded')),
              onError: toastRefusal,
            })
          }
        >
          {t('app.pages.establishment.holidays.reload')}
        </Button>
        <Popover open={adding} onOpenChange={setAdding}>
          <PopoverTrigger asChild>
            <Button type="button" variant="primary" disabled={!data}>
              {t('app.pages.establishment.holidays.add')}
            </Button>
          </PopoverTrigger>
          <PopoverContent align="start" className="w-80">
            <AddHolidayForm
              establishmentId={establishmentId}
              year={year}
              dateFormat={dateFormat}
              onDone={() => setAdding(false)}
            />
          </PopoverContent>
        </Popover>
      </div>

      {data && data.reminders.length > 0 && (
        <WarningBanner label={t('app.pages.establishment.holidays.remindersLabel')}>
          <ul>
            {data.reminders.map((reminder) => (
              <li key={`${reminder.origin}:${reminder.key}`}>
                {t('app.pages.establishment.holidays.reminder', {
                  name: reminder.name,
                  date: formatShortDate(reminder.date),
                })}
              </li>
            ))}
          </ul>
        </WarningBanner>
      )}
      {data?.load.failed_source && (
        <WarningBanner>
          {t('app.pages.establishment.holidays.sourceUnavailable', {
            date: formatDayMonthYear(data.load.consulted_at),
          })}
        </WarningBanner>
      )}

      {holidays.isError && !data ? (
        <p role="alert">
          {holidays.error instanceof ApiRequestError && isApiError(holidays.error.body)
            ? codeText(holidays.error.body.code, holidays.error.body.params)
            : t('app.pages.establishment.holidays.unavailable')}
        </p>
      ) : !data ? (
        <p role="status" aria-live="polite">
          {t('app.pages.establishment.holidays.loading')}
        </p>
      ) : (
        <>
          <p className="text-muted-foreground">
            {t('app.pages.establishment.holidays.source', {
              source: data.load.source,
              date: formatDayMonthYear(data.load.consulted_at),
            })}
          </p>
          {rows.length === 0 ? (
            <EmptyState>{t('app.pages.establishment.holidays.empty', { year: data.year })}</EmptyState>
          ) : (
            <Table>
              <caption className="sr-only">{t('app.pages.establishment.holidays.caption', { year: data.year })}</caption>
              <TableHeader>
                <TableRow>
                  <TableHead>{t('app.pages.establishment.holidays.date')}</TableHead>
                  <TableHead>{t('app.pages.establishment.holidays.name')}</TableHead>
                  <TableHead>{t('app.pages.establishment.holidays.origin')}</TableHead>
                  <TableHead>
                    <span className="sr-only">{t('app.editableTable.actions')}</span>
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {rows.map((row) => {
                  if (row.type === 'deleted') {
                    return (
                      <DeletedRow
                        key={`deleted:${row.holiday.key}`}
                        holiday={row.holiday}
                        pending={revert.isPending}
                        onRestore={() => restore(row.holiday.key, displayName(row.holiday), 'restored')}
                      />
                    )
                  }
                  const holiday = row.holiday
                  return editing === rowKey(holiday) ? (
                    <EditRow
                      key={rowKey(holiday)}
                      establishmentId={establishmentId}
                      holiday={holiday}
                      year={data.year}
                      dateFormat={dateFormat}
                      onDone={() => setEditing(null)}
                    />
                  ) : (
                    <TableRow key={rowKey(holiday)}>
                      <TableCell className="tabular-nums whitespace-nowrap">{formatDate(holiday.date)}</TableCell>
                      <TableCell>
                        <span className="flex flex-wrap items-center gap-2">
                          <NameCell holiday={holiday} />
                          {holiday.to_confirm && holiday.kind === 'holiday' && (
                            <Badge variant="outline" className="border-status-warning text-status-warning">
                              <CalendarClockIcon aria-hidden="true" />
                              {t('app.pages.establishment.holidays.toConfirm')}
                            </Badge>
                          )}
                        </span>
                      </TableCell>
                      <TableCell className="text-muted-foreground">{originText(holiday, data)}</TableCell>
                      <TableCell className="text-right whitespace-nowrap">
                        <span className="inline-flex items-center gap-1">
                          {/* « Confirmer » et « Décaler » : jamais sur un jour travaillé (dates officielles). */}
                          {holiday.to_confirm && holiday.kind === 'holiday' && (
                            <>
                              <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                aria-label={t('app.pages.establishment.holidays.confirmLabel', {
                                  name: holiday.name,
                                  date: formatDate(holiday.date),
                                })}
                                onClick={() => confirm.mutate(holiday, { onError: toastRefusal })}
                              >
                                {t('app.pages.establishment.holidays.confirm')}
                              </Button>
                              <DropdownMenu>
                                <DropdownMenuTrigger asChild>
                                  <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    aria-label={t('app.pages.establishment.holidays.shiftLabel', { name: holiday.name })}
                                  >
                                    {t('app.pages.establishment.holidays.shift')}
                                  </Button>
                                </DropdownMenuTrigger>
                                <DropdownMenuContent align="end">
                                  <DropdownMenuItem onSelect={() => shiftBy(holiday, -1)}>
                                    {t('app.pages.establishment.holidays.shiftBefore')}
                                  </DropdownMenuItem>
                                  <DropdownMenuItem onSelect={() => shiftBy(holiday, 1)}>
                                    {t('app.pages.establishment.holidays.shiftAfter')}
                                  </DropdownMenuItem>
                                </DropdownMenuContent>
                              </DropdownMenu>
                            </>
                          )}
                          <DropdownMenu>
                            <DropdownMenuTrigger asChild>
                              <Button
                                variant="ghost"
                                size="icon"
                                aria-label={t('app.pages.establishment.holidays.menu', {
                                  name: displayName(holiday),
                                  date: formatDate(holiday.date),
                                })}
                              >
                                <EllipsisIcon aria-hidden="true" />
                              </Button>
                            </DropdownMenuTrigger>
                            <DropdownMenuContent align="end">
                              <DropdownMenuItem onSelect={() => setEditing(rowKey(holiday))}>
                                {holiday.origin === 'manual'
                                  ? t('app.pages.establishment.holidays.edit')
                                  : t('app.pages.establishment.holidays.correct')}
                              </DropdownMenuItem>
                              {holiday.origin === 'source' && holiday.corrected && (
                                <DropdownMenuItem onSelect={() => restore(holiday.key, displayName(holiday), 'reverted')}>
                                  {t('app.pages.establishment.holidays.revert')}
                                </DropdownMenuItem>
                              )}
                              <DropdownMenuItem variant="destructive" onSelect={() => setDeleting(holiday)}>
                                {t('app.pages.establishment.holidays.delete')}
                              </DropdownMenuItem>
                            </DropdownMenuContent>
                          </DropdownMenu>
                        </span>
                      </TableCell>
                    </TableRow>
                  )
                })}
              </TableBody>
            </Table>
          )}
        </>
      )}

      <AlertDialog
        open={deleting !== null}
        onOpenChange={(open) => {
          if (!open) setDeleting(null)
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {t('app.pages.establishment.holidays.deleteTitle', { name: deleting ? displayName(deleting) : '' })}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {deleting?.origin === 'manual'
                ? t('app.pages.establishment.holidays.deleteManual')
                : t('app.pages.establishment.holidays.deleteSource')}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{t('app.pages.establishment.holidays.cancel')}</AlertDialogCancel>
            <AlertDialogAction
              variant="destructive"
              onClick={() => {
                if (deleting) remove.mutate(deleting, { onError: toastRefusal })
              }}
            >
              {t('app.pages.establishment.holidays.deleteConfirm')}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}
