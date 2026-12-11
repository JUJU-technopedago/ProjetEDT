import { codeText } from '@/features/establishment/establishment-api'
import { t } from '@/i18n'
import { formatDate } from '@/lib/format'
import type { MissingPrerequisite } from './months-api'

const MISSING: Record<MissingPrerequisite, string> = {
  rooms: 'app.pages.months.missing.rooms',
  course_types: 'app.pages.months.missing.course_types',
  teachers: 'app.pages.months.missing.teachers',
}

const listFormat = new Intl.ListFormat('fr-FR', { style: 'long', type: 'conjunction' })

/** « Pour créer un mois, ajoutez d'abord une salle et un professeur actif. » */
export function createBlockedText(missing: readonly MissingPrerequisite[]): string {
  return t('app.pages.months.createBlocked', {
    missing: listFormat.format(missing.map((item) => t(MISSING[item]))),
  })
}

/** Texte d'un refus ; `end_date` (ISO) mis en forme : « vendredi 9 avril 2027 ». */
export function refusalText(code: string, params: Record<string, unknown> = {}): string {
  const shown = { ...params }
  if (typeof shown.end_date === 'string') shown.end_date = formatDate(shown.end_date, { year: true })
  return codeText(code, shown)
}
