import { type FormEvent, type ReactNode, useId, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { t } from '@/i18n'
import type { AbsencePeriod } from '@/lib/format'
import type { AbsenceFormError } from './absences-api'

const DAY_MINUTES = 24 * 60

const pad = (value: number) => String(value).padStart(2, '0')

/** Minutes → valeur d'un `<input type="time">` (`780` → « 13:00 ») ; 24 h n'y a pas de forme → vide. */
function timeText(minutes: number): string {
  if (minutes < 0 || minutes >= DAY_MINUTES) return ''
  return `${pad(Math.floor(minutes / 60))}:${pad(minutes % 60)}`
}

/** Valeur d'un `<input type="time">` (obligatoire quand il est affiché) → minutes. */
function minutesOf(text: string): number {
  const match = /^(\d{2}):(\d{2})/.exec(text)
  return match ? Number(match[1]) * 60 + Number(match[2]) : Number.NaN
}

/**
 * Formulaire d'une absence, sans motif ni type (story 2.7, réutilisé par la story 3.4).
 * « Un jour » : une case « Journée entière » (cochée par défaut) ; décochée, « Heure de
 * début » et « Heure de fin ». « Une période » : une case « Journée entière » par date ;
 * décochée au départ, « Part à » ; décochée au retour, « Revient à » (« 3 mars 13 h – 14
 * mars » : départ décoché, retour coché). Une heure affichée est obligatoire. Les heures
 * suivent le pas de saisie de l'établissement (`step`, en minutes). Aucune règle ici : le
 * serveur juge, et son refus s'affiche sous le champ concerné (`error`).
 */
export function AbsenceForm({
  step,
  initial,
  title,
  submitLabel,
  pending,
  error,
  onSubmit,
  onCancel,
  extraActions,
}: {
  step: number
  initial?: AbsencePeriod
  title: string
  submitLabel: string
  pending: boolean
  error: AbsenceFormError | null
  onSubmit: (absence: AbsencePeriod) => void
  onCancel: () => void
  extraActions?: ReactNode
}) {
  const id = useId()
  const initialPeriod = initial ? initial.start_date !== initial.end_date : false
  const initialWholeDay = initial ? initial.start_minute === 0 && initial.end_minute === DAY_MINUTES : true
  const [period, setPeriod] = useState(initialPeriod)
  const [start, setStart] = useState(initial?.start_date ?? '')
  const [end, setEnd] = useState(initial?.end_date ?? '')
  // « Un jour » : une seule case. « Une période » : une case par date.
  const [wholeDay, setWholeDay] = useState(initialWholeDay)
  const [wholeStart, setWholeStart] = useState(initial && initialPeriod ? initial.start_minute === 0 : true)
  const [wholeEnd, setWholeEnd] = useState(initial && initialPeriod ? initial.end_minute === DAY_MINUTES : true)
  const [startTime, setStartTime] = useState(initial && !(initialPeriod ? initial.start_minute === 0 : initialWholeDay) ? timeText(initial.start_minute) : '')
  const [endTime, setEndTime] = useState(
    initial && !(initialPeriod ? initial.end_minute === DAY_MINUTES : initialWholeDay) ? timeText(initial.end_minute) : '',
  )

  const showStartTime = period ? !wholeStart : !wholeDay
  const showEndTime = period ? !wholeEnd : !wholeDay

  function submit(event: FormEvent) {
    event.preventDefault()
    onSubmit({
      start_date: start,
      start_minute: showStartTime ? minutesOf(startTime) : 0,
      end_date: period ? end : start,
      end_minute: showEndTime ? minutesOf(endTime) : DAY_MINUTES,
    })
  }

  // Un refus d'un champ masqué (fin d'un jour seul, heure d'une journée entière) s'affiche
  // sous le formulaire.
  const shown = new Set([
    'start_date',
    ...(period ? ['end_date'] : []),
    ...(showStartTime ? ['start_minute'] : []),
    ...(showEndTime ? ['end_minute'] : []),
  ])
  const errorFor = (field: string) =>
    error && (error.field === field || (field === '' && !shown.has(error.field))) ? (
      <p id={`${id}-${field || 'form'}-error`} role="alert" className="typo-label text-destructive">
        {error.text}
      </p>
    ) : null
  const invalid = (field: string) => (error?.field === field ? true : undefined)
  const described = (field: string) => (error?.field === field ? `${id}-${field}-error` : undefined)
  const timeStep = step * 60

  const wholeDayBox = (checked: boolean, onChange: (checked: boolean) => void) => (
    <label className="flex items-center gap-2">
      <input type="checkbox" className="size-4 accent-primary" checked={checked} onChange={(event) => onChange(event.target.checked)} />
      {t('app.pages.establishment.teachers.absences.wholeDay')}
    </label>
  )
  const timeField = (field: 'start_minute' | 'end_minute', label: string, value: string, onChange: (value: string) => void) => (
    <div className="flex flex-col gap-1">
      <label htmlFor={`${id}-${field}`}>{label}</label>
      <Input
        id={`${id}-${field}`}
        type="time"
        step={timeStep}
        required
        value={value}
        onChange={(event) => onChange(event.target.value)}
        aria-invalid={invalid(field)}
        aria-describedby={described(field)}
      />
      {errorFor(field)}
    </div>
  )
  const dateField = (field: 'start_date' | 'end_date', label: string, value: string, onChange: (value: string) => void) => (
    <div className="flex flex-col gap-1">
      <label id={`${id}-${field}-label`} htmlFor={`${id}-${field}`}>
        {label}
      </label>
      <Input
        id={`${id}-${field}`}
        type="date"
        value={value}
        required
        onChange={(event) => onChange(event.target.value)}
        aria-invalid={invalid(field)}
        aria-describedby={described(field)}
      />
      {errorFor(field)}
    </div>
  )
  const changeStart = (value: string) => {
    setStart(value)
    // « Au » suit « Du » tant qu'il le précède : la période par défaut n'est jamais inversée.
    if (value && end < value) setEnd(value)
  }

  return (
    <form className="flex flex-col gap-3 rounded-md border p-3" onSubmit={submit} aria-label={title}>
      <fieldset className="flex gap-4">
        <legend className="sr-only">{t('app.pages.establishment.teachers.absences.kind')}</legend>
        <label className="flex items-center gap-1.5">
          <input type="radio" name={`${id}-kind`} checked={!period} onChange={() => setPeriod(false)} />
          {t('app.pages.establishment.teachers.absences.oneDay')}
        </label>
        <label className="flex items-center gap-1.5">
          <input
            type="radio"
            name={`${id}-kind`}
            checked={period}
            onChange={() => {
              setPeriod(true)
              if (!end || end < start) setEnd(start)
            }}
          />
          {t('app.pages.establishment.teachers.absences.period')}
        </label>
      </fieldset>
      {period ? (
        <div className="flex flex-wrap gap-6">
          <div role="group" aria-labelledby={`${id}-start_date-label`} className="flex flex-col gap-2">
            {dateField('start_date', t('app.pages.establishment.teachers.absences.from'), start, changeStart)}
            {wholeDayBox(wholeStart, setWholeStart)}
            {!wholeStart && timeField('start_minute', t('app.pages.establishment.teachers.absences.leaves'), startTime, setStartTime)}
          </div>
          <div role="group" aria-labelledby={`${id}-end_date-label`} className="flex flex-col gap-2">
            {dateField('end_date', t('app.pages.establishment.teachers.absences.to'), end, setEnd)}
            {wholeDayBox(wholeEnd, setWholeEnd)}
            {!wholeEnd && timeField('end_minute', t('app.pages.establishment.teachers.absences.returns'), endTime, setEndTime)}
          </div>
        </div>
      ) : (
        <>
          {dateField('start_date', t('app.pages.establishment.teachers.absences.day'), start, changeStart)}
          {wholeDayBox(wholeDay, setWholeDay)}
          {!wholeDay && (
            <div className="flex flex-wrap gap-3">
              {timeField('start_minute', t('app.pages.establishment.teachers.absences.startTime'), startTime, setStartTime)}
              {timeField('end_minute', t('app.pages.establishment.teachers.absences.endTime'), endTime, setEndTime)}
            </div>
          )}
        </>
      )}
      {errorFor('')}
      <div className="flex flex-wrap justify-end gap-2">
        {extraActions}
        <Button type="button" variant="outline" onClick={onCancel}>
          {t('app.pages.establishment.teachers.absences.cancel')}
        </Button>
        <Button type="submit" variant="primary" disabled={pending}>
          {submitLabel}
        </Button>
      </div>
    </form>
  )
}
