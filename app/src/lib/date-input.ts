/**
 * Saisie des dates (story 2.11) : fonctions pures du champ de date à segments
 * (`components/date-field.tsx`). Le format de saisie est un réglage de l'établissement
 * (`DD/MM/YYYY` ou `YYYY/MM/DD`) ; seule la saisie le suit, la valeur échangée avec le
 * serveur est toujours une date ISO `AAAA-MM-JJ`.
 */

import { t } from '@/i18n'

export type DateInputFormat = 'DD/MM/YYYY' | 'YYYY/MM/DD'

export type Segment = 'day' | 'month' | 'year'

/** Chiffres tapés dans chaque case, éventuellement partiels (`''` = case vide). */
export type Segments = Record<Segment, string>

export const EMPTY_SEGMENTS: Segments = { day: '', month: '', year: '' }

/** Nombre de chiffres d'une case complète. */
export const SEGMENT_LENGTH: Record<Segment, number> = { day: 2, month: 2, year: 4 }

const ISO_DATE = /^(\d{4})-(\d{2})-(\d{2})$/

const pad = (value: number, length: number) => String(value).padStart(length, '0')

/** Ordre des cases selon le format réglé. */
export function segmentOrder(format: DateInputFormat): Segment[] {
  return format === 'YYYY/MM/DD' ? ['year', 'month', 'day'] : ['day', 'month', 'year']
}

/** Nombre de jours d'un mois (`month` de 1 à 12) : `daysInMonth(2028, 2)` → 29. */
export function daysInMonth(year: number, month: number): number {
  return new Date(Date.UTC(year, month, 0)).getUTCDate()
}

/** Bornes d'une case ; le jour dépend du mois (et de l'année) quand ils sont connus. */
export function segmentRange(segment: Segment, segments: Segments): { min: number; max: number } {
  if (segment === 'month') return { min: 1, max: 12 }
  // Années sur quatre chiffres seulement (1000–9999) : « 0027 » n'est pas une date.
  if (segment === 'year') return { min: 1000, max: 9999 }
  const month = Number(segments.month)
  if (!(month >= 1 && month <= 12)) return { min: 1, max: 31 }
  // Année inconnue : une année bissextile, pour accepter le 29 février.
  const year = segments.year.length === 4 ? Number(segments.year) : 2000
  return { min: 1, max: daysInMonth(year, month) }
}

/** Les trois cases sont remplies (deux chiffres, deux chiffres, quatre chiffres). */
export function isComplete(segments: Segments): boolean {
  return (Object.keys(SEGMENT_LENGTH) as Segment[]).every((segment) => segments[segment].length === SEGMENT_LENGTH[segment])
}

/** Cases → date ISO ; `''` si une case est incomplète ou si la date n'existe pas (31/02). */
export function segmentsToIso(segments: Segments): string {
  if (!isComplete(segments)) return ''
  const year = Number(segments.year)
  const month = Number(segments.month)
  const day = Number(segments.day)
  if (year < 1000 || month < 1 || month > 12 || day < 1 || day > daysInMonth(year, month)) return ''
  return `${segments.year}-${segments.month}-${segments.day}`
}

/** Date ISO → cases ; une valeur vide ou mal formée donne des cases vides. */
export function isoToSegments(iso: string): Segments {
  const match = ISO_DATE.exec(iso)
  return match ? { year: match[1], month: match[2], day: match[3] } : { ...EMPTY_SEGMENTS }
}

/** Date ISO → texte dans le format réglé : `2027-03-10` → « 10/03/2027 » ou « 2027/03/10 ». */
export function formatInputDate(iso: string, format: DateInputFormat): string {
  const segments = isoToSegments(iso)
  return segmentOrder(format)
    .map((segment) => segments[segment])
    .join('/')
}

/**
 * Lecture d'une date collée (« 1/3/2027 », « 01-03-2027 », « 2027.03.01 ») : trois nombres
 * séparés par `/`, `-`, `.` ou des espaces. Une partie de quatre chiffres en tête ou en fin
 * désigne l'année ; sinon, l'ordre est celui du format réglé. `null` si le texte n'est pas
 * une date lisible (jour 1–31, mois 1–12, année sur quatre chiffres).
 */
export function parsePastedDate(text: string, format: DateInputFormat): Segments | null {
  const parts = text.trim().split(/[\s./-]+/)
  if (parts.length !== 3 || parts.some((part) => !/^\d{1,4}$/.test(part))) return null
  let order = segmentOrder(format)
  if (parts[0].length === 4) order = ['year', 'month', 'day']
  else if (parts[2].length === 4) order = ['day', 'month', 'year']
  const read = Object.fromEntries(order.map((segment, index) => [segment, parts[index]])) as Segments
  const day = Number(read.day)
  const month = Number(read.month)
  if (read.year.length !== 4 || read.day.length > 2 || read.month.length > 2) return null
  if (day < 1 || day > 31 || month < 1 || month > 12) return null
  return { year: read.year, month: pad(month, 2), day: pad(day, 2) }
}

/**
 * Un chiffre tapé dans une case. `typing` : la case a déjà reçu un chiffre depuis qu'elle a
 * le curseur (sinon le chiffre remplace son contenu). Renvoie la nouvelle valeur de la case
 * et `advance` quand elle est complète : deux chiffres, ou un chiffre qui ne peut pas en
 * recevoir un second (4 pour le jour, 2 pour le mois) ; quatre chiffres pour l'année.
 */
export function typeDigit(
  current: string,
  digit: string,
  segment: Segment,
  typing: boolean,
): { value: string; advance: boolean } {
  if (segment === 'year') {
    const value = typing && current.length < 4 ? current + digit : digit
    return { value, advance: value.length === 4 }
  }
  const max = segment === 'day' ? 31 : 12
  if (typing && current.length === 1) {
    const combined = Number(current + digit)
    if (combined >= 1 && combined <= max) return { value: current + digit, advance: true }
    // « 00 » : la case attend toujours un chiffre non nul.
    if (combined === 0) return { value: '0', advance: false }
  }
  // Premier chiffre (ou second qui dépasserait le maximum : il recommence la case).
  if (Number(digit) * 10 > max) return { value: pad(Number(digit), 2), advance: true }
  return { value: digit, advance: false }
}

/** Case quittée avec un seul chiffre : « 4 » → « 04 » ; « 0 » → vide. L'année reste telle quelle. */
export function completeSegment(value: string, segment: Segment): string {
  if (segment === 'year' || value.length !== 1) return value
  return value === '0' ? '' : pad(Number(value), 2)
}

/**
 * `↑` (`delta = 1`) ou `↓` (`-1`) dans une case : le jour et le mois bouclent (31 → 01) ;
 * une case vide prend le minimum (`↑`) ou le maximum (`↓`) ; l'année vide ou incomplète
 * prend `currentYear`.
 */
export function stepSegment(segments: Segments, segment: Segment, delta: 1 | -1, currentYear: number): string {
  const { min, max } = segmentRange(segment, segments)
  const value = segments[segment]
  const length = SEGMENT_LENGTH[segment]
  // Année vide ou incomplète (« 202 ») : l'année courante.
  if (segment === 'year' && value.length < length) return pad(currentYear, length)
  if (value === '' || Number(value) === 0) {
    return pad(delta === 1 ? min : max, length)
  }
  const current = Number(value)
  if (segment === 'year') return pad(Math.min(max, Math.max(min, current + delta)), length)
  let next = current + delta
  if (next > max) next = min
  if (next < min) next = max
  return pad(next, length)
}

/** Aide du champ dans le format réglé : « JJ/MM/AAAA » ou « AAAA/MM/JJ ». */
export function dateInputPattern(format: DateInputFormat): string {
  return format === 'YYYY/MM/DD' ? t('app.dateField.hintYmd') : t('app.dateField.hintDmy')
}

/** Message d'une date incomplète ou inexistante, signalée sous le champ sans envoi au serveur. */
export function invalidDateText(format: DateInputFormat): string {
  return t('app.dateField.invalid', { pattern: dateInputPattern(format) })
}
