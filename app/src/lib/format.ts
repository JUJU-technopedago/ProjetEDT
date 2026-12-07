import { t } from '@/i18n'

/**
 * Seul module de mise en forme des dates et heures de la SPA (UX-DR35, AD-10).
 *
 * Entrées au format de l'architecture : dates ISO `AAAA-MM-JJ`, mois `AAAA-MM`,
 * heures de la journée en minutes entières depuis minuit (`540` = 9 h). Heure locale de
 * l'établissement, sans fuseau : la date est construite en UTC et mise en forme avec
 * `timeZone: 'UTC'`, pour que le fuseau du navigateur ne décale rien.
 */
export const LOCALE = 'fr-FR'

const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/
const ISO_MONTH = /^(\d{4})-(\d{2})$/

function utcDate(year: number, month: number, day: number, source: string): Date {
  const date = new Date(Date.UTC(year, month - 1, day))
  if (date.getUTCFullYear() !== year || date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day) {
    throw new RangeError(`Date invalide : ${source}`)
  }
  return date
}

const dateFormat = new Intl.DateTimeFormat(LOCALE, {
  weekday: 'long',
  day: 'numeric',
  month: 'long',
  timeZone: 'UTC',
})
const dateWithYearFormat = new Intl.DateTimeFormat(LOCALE, {
  weekday: 'long',
  day: 'numeric',
  month: 'long',
  year: 'numeric',
  timeZone: 'UTC',
})
const shortDateFormat = new Intl.DateTimeFormat(LOCALE, {
  weekday: 'short',
  day: 'numeric',
  month: 'long',
  timeZone: 'UTC',
})
const dayMonthYearFormat = new Intl.DateTimeFormat(LOCALE, {
  day: 'numeric',
  month: 'long',
  year: 'numeric',
  timeZone: 'UTC',
})
const monthFormat = new Intl.DateTimeFormat(LOCALE, { month: 'long', year: 'numeric', timeZone: 'UTC' })
const hourFormat = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 0 })
const minuteFormat = new Intl.NumberFormat(LOCALE, { minimumIntegerDigits: 2, maximumFractionDigits: 0 })

/** `2027-03-02` → « mardi 2 mars » (ou « mardi 2 mars 2027 » avec `year`). */
export function formatDate(iso: string, { year = false }: { year?: boolean } = {}): string {
  const match = ISO_DATE.exec(iso)
  if (!match) throw new RangeError(`Date ISO attendue : ${iso}`)
  const date = utcDate(Number(match[1]), Number(match[2]), Number(match[3]), iso)
  return (year ? dateWithYearFormat : dateFormat).format(date)
}

function parseIsoDate(iso: string): Date {
  const match = ISO_DATE.exec(iso)
  if (!match) throw new RangeError(`Date ISO attendue : ${iso}`)
  return utcDate(Number(match[1]), Number(match[2]), Number(match[3]), iso)
}

/** `2027-04-08` → « jeu. 8 avril » (jour abrégé, sans l'année). */
export function formatShortDate(iso: string): string {
  return shortDateFormat.format(parseIsoDate(iso))
}

/** `2026-11-29` (ou un horodatage `2026-11-29T10:00:00Z`, jour UTC) → « 29 novembre 2026 ». */
export function formatDayMonthYear(iso: string): string {
  return dayMonthYearFormat.format(parseIsoDate(iso.slice(0, 10)))
}

/** `2027-03` (ou une date `2027-03-02`) → « mars 2027 ». */
export function formatMonth(iso: string): string {
  const month = ISO_MONTH.exec(iso)
  if (month) return monthFormat.format(utcDate(Number(month[1]), Number(month[2]), 1, iso))
  const date = ISO_DATE.exec(iso)
  if (!date) throw new RangeError(`Mois ISO attendu : ${iso}`)
  // Date complète : le jour est vérifié aussi.
  return monthFormat.format(utcDate(Number(date[1]), Number(date[2]), Number(date[3]), iso))
}

/** Minutes depuis minuit → heure sur 24 h : `540` → « 9 h », `570` → « 9 h 30 ». */
export function formatTime(minutes: number): string {
  if (!Number.isInteger(minutes) || minutes < 0 || minutes > 24 * 60) {
    throw new RangeError(`Minutes entières entre 0 et 1440 attendues : ${minutes}`)
  }
  const hour = hourFormat.format(Math.floor(minutes / 60))
  const minute = minutes % 60
  return minute === 0
    ? t('app.format.time', { hour })
    : t('app.format.timeWithMinutes', { hour, minute: minuteFormat.format(minute) })
}

/** Plage horaire en minutes depuis minuit : `540`, `720` → « 9 h–12 h ». */
export function formatTimeRange(start: number, end: number): string {
  return `${formatTime(start)}–${formatTime(end)}`
}

const dayMonthFormat = new Intl.DateTimeFormat(LOCALE, { day: 'numeric', month: 'long', timeZone: 'UTC' })
const dayMonthYearShortFormat = new Intl.DateTimeFormat(LOCALE, {
  day: 'numeric',
  month: 'long',
  year: 'numeric',
  timeZone: 'UTC',
})
const DAY_MINUTES = 24 * 60

/** Absence `[start_date start_minute, end_date end_minute)` (AD-10, journée entière `0 → 1440`). */
export type AbsencePeriod = { start_date: string; start_minute: number; end_date: string; end_minute: number }

/**
 * Puce d'une absence (story 2.7) :
 * « mer. 10 mars · journée », « mer. 10 mars · 9 h–12 h » (un jour) ;
 * « 3–14 mars », « 25 mars – 5 avril », « 3 mars 13 h – 14 mars » (une période ; l'année
 * n'apparaît que si la période change d'année).
 */
export function formatAbsence({ start_date, start_minute, end_date, end_minute }: AbsencePeriod): string {
  if (start_date === end_date) {
    const wholeDay = start_minute === 0 && end_minute === DAY_MINUTES
    const when = wholeDay ? t('app.format.wholeDay') : formatTimeRange(start_minute, end_minute)
    return `${formatShortDate(start_date)} · ${when}`
  }
  const start = parseIsoDate(start_date)
  const end = parseIsoDate(end_date)
  const sameYear = start.getUTCFullYear() === end.getUTCFullYear()
  const format = sameYear ? dayMonthFormat : dayMonthYearShortFormat
  const startHour = start_minute === 0 ? '' : ` ${formatTime(start_minute)}`
  const endHour = end_minute === DAY_MINUTES ? '' : ` ${formatTime(end_minute)}`
  if (!startHour && !endHour && sameYear && start.getUTCMonth() === end.getUTCMonth()) {
    return `${start.getUTCDate()}–${format.format(end)}`
  }
  return `${format.format(start)}${startHour} – ${format.format(end)}${endHour}`
}

/** Date du jour du navigateur, au format ISO `AAAA-MM-JJ` (heure locale). */
export function todayIso(now: Date = new Date()): string {
  const pad = (value: number) => String(value).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

const durationHourFormat = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 0 })

/** Durée en minutes → « 60 h », « 55 h 30 », « 45 min » (volumes horaires). */
export function formatDuration(minutes: number): string {
  if (!Number.isInteger(minutes) || minutes < 0) {
    throw new RangeError(`Minutes entières positives attendues : ${minutes}`)
  }
  if (minutes < 60) return t('app.format.durationMinutes', { minutes })
  const hours = durationHourFormat.format(Math.floor(minutes / 60))
  const minute = minutes % 60
  return minute === 0
    ? t('app.format.duration', { hours })
    : t('app.format.durationWithMinutes', { hours, minute: minuteFormat.format(minute) })
}

// 1er janvier 2024 : un lundi (jour ISO 1).
const weekdayFormats = {
  long: new Intl.DateTimeFormat(LOCALE, { weekday: 'long', timeZone: 'UTC' }),
  short: new Intl.DateTimeFormat(LOCALE, { weekday: 'short', timeZone: 'UTC' }),
  narrow: new Intl.DateTimeFormat(LOCALE, { weekday: 'narrow', timeZone: 'UTC' }),
}

/** Jour ISO (1 = lundi … 7 = dimanche) → « lundi » (`long`), « lun. » (`short`) ou « L » (`narrow`). */
export function formatWeekday(isoDay: number, style: keyof typeof weekdayFormats = 'long'): string {
  if (!Number.isInteger(isoDay) || isoDay < 1 || isoDay > 7) throw new RangeError(`Jour ISO attendu : ${isoDay}`)
  return weekdayFormats[style].format(new Date(Date.UTC(2024, 0, isoDay)))
}

const regionNames = new Intl.DisplayNames([LOCALE], { type: 'region', fallback: 'code' })

/** Code pays ISO 3166-1 alpha-2 → nom en français : `FR` → « France ». */
export function formatCountry(code: string): string {
  try {
    return regionNames.of(code) ?? code
  } catch {
    return code
  }
}
