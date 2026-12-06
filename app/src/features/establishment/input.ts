import { LOCALE } from '@/lib/format'

/**
 * Conversions saisie ↔ API des tableaux de configuration. Aucune règle ici : le serveur juge
 * chaque valeur (une saisie illisible part en `null`, refusée avec son champ).
 */

const hoursFormat = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 2, useGrouping: false })

/** Nombre saisi (« 60 », « 16,5 », « 16.5 ») ; toute autre saisie → `null`. */
export function numberOf(text: string): number | null {
  const cleaned = text.trim()
  return /^\d+([.,]\d+)?$/.test(cleaned) ? Number(cleaned.replace(',', '.')) : null
}

/** Minutes → heures saisissables (« 32 », « 16,5 »). */
export const hoursText = (minutes: number) => hoursFormat.format(minutes / 60)

/** Heures saisies (virgule acceptée) → minutes entières ; illisible → `null`. */
export function minutesOfHours(text: string): number | null {
  const hours = numberOf(text)
  return hours === null ? null : Math.round(hours * 60)
}
