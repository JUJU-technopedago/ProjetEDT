import { t } from '@/i18n'
import { formatTimeRange, formatWeekday } from '@/lib/format'

/**
 * Grille des indisponibilités récurrentes (story 2.5) : logique pure, sans règle métier.
 *
 * Lundi à samedi (jours ISO 1–6), de 7 h à 22 h, par cellules du pas de saisie de
 * l'établissement (`time_step_minutes` des réglages, 30 ou 60 min : story 2.9), passé en
 * paramètre `step`. Une cellule cochée (`true`) est indisponible. La SPA envoie les cellules
 * cochées regroupées en plages continues ; le serveur valide, fusionne et trie.
 */

export const GRID_START_MINUTE = 7 * 60
export const GRID_END_MINUTE = 22 * 60
export const GRID_WEEKDAYS = [1, 2, 3, 4, 5, 6] as const

/** Nombre de lignes de la grille pour le pas `step` (30 lignes à 30 min, 15 à 1 h). */
export const gridRows = (step: number) => (GRID_END_MINUTE - GRID_START_MINUTE) / step

export type Slot = { weekday: number; start_minute: number; end_minute: number }

/** Grille `[jour 0–5][ligne]` ; `true` = indisponible. */
export type Grid = readonly (readonly boolean[])[]

/** Cellule : jour (0 = lundi … 5 = samedi) et ligne (0 = première cellule après 7 h). */
export type Cell = { day: number; row: number }

/** Rectangle de cellules, bornes comprises. */
export type Rect = { fromDay: number; toDay: number; fromRow: number; toRow: number }

export const cellStart = (row: number, step: number) => GRID_START_MINUTE + row * step
export const cellEnd = (row: number, step: number) => cellStart(row + 1, step)

/** Ligne qui commence à l'heure pleine (trait plus marqué). */
export const isFullHour = (row: number, step: number) => cellStart(row, step) % 60 === 0

export const emptyGrid = (step: number): Grid =>
  GRID_WEEKDAYS.map(() => Array<boolean>(gridRows(step)).fill(false))

/** Plages → cellules cochées (une cellule est cochée si elle recoupe une plage). */
export function gridOf(slots: readonly Slot[], step: number): Grid {
  return GRID_WEEKDAYS.map((weekday) =>
    Array.from({ length: gridRows(step) }, (_, row) =>
      slots.some(
        (slot) =>
          slot.weekday === weekday && slot.start_minute < cellEnd(row, step) && slot.end_minute > cellStart(row, step),
      ),
    ),
  )
}

/** Cellules cochées → plages continues, triées par jour puis début. */
export function slotsOf(grid: Grid, step: number): Slot[] {
  const slots: Slot[] = []
  grid.forEach((rows, day) => {
    let start: number | null = null
    rows.forEach((on, row) => {
      if (on && start === null) start = row
      if (!on && start !== null) {
        slots.push({ weekday: GRID_WEEKDAYS[day], start_minute: cellStart(start, step), end_minute: cellStart(row, step) })
        start = null
      }
    })
    if (start !== null) {
      slots.push({ weekday: GRID_WEEKDAYS[day], start_minute: cellStart(start, step), end_minute: GRID_END_MINUTE })
    }
  })
  return slots
}

export const sameGrid = (a: Grid, b: Grid) => a.every((rows, day) => rows.every((on, row) => on === b[day][row]))

/** Rectangle entre deux cellules, quel que soit le sens du geste. */
export function rectOf(a: Cell, b: Cell): Rect {
  return {
    fromDay: Math.min(a.day, b.day),
    toDay: Math.max(a.day, b.day),
    fromRow: Math.min(a.row, b.row),
    toRow: Math.max(a.row, b.row),
  }
}

export const inRect = (rect: Rect, { day, row }: Cell) =>
  day >= rect.fromDay && day <= rect.toDay && row >= rect.fromRow && row <= rect.toRow

/** Toutes les cellules du rectangle prennent `value`. */
export function fillRect(grid: Grid, rect: Rect, value: boolean): Grid {
  return grid.map((rows, day) => rows.map((on, row) => (inRect(rect, { day, row }) ? value : on)))
}

/** Une cellule prend l'inverse de son état. */
export function toggleCell(grid: Grid, cell: Cell): Grid {
  return fillRect(grid, rectOf(cell, cell), !grid[cell.day][cell.row])
}

/** Mardi à samedi reçoivent la colonne du lundi. */
export const copyMonday = (grid: Grid): Grid => grid.map(() => [...grid[0]])

/** Cellule voisine dans la direction d'une flèche, bornée à la grille de `rows` lignes ; `null` pour une autre touche. */
export function moveCell(cell: Cell, key: string, rows: number): Cell | null {
  const clamp = (value: number, max: number) => Math.min(Math.max(value, 0), max)
  switch (key) {
    case 'ArrowUp':
      return { ...cell, row: clamp(cell.row - 1, rows - 1) }
    case 'ArrowDown':
      return { ...cell, row: clamp(cell.row + 1, rows - 1) }
    case 'ArrowLeft':
      return { ...cell, day: clamp(cell.day - 1, GRID_WEEKDAYS.length - 1) }
    case 'ArrowRight':
      return { ...cell, day: clamp(cell.day + 1, GRID_WEEKDAYS.length - 1) }
    default:
      return null
  }
}

type Schedule = { weekdays: readonly number[]; start_minute: number; end_minute: number }

/** Cellules recoupant un horaire de type de cours (hachurées en repère). */
export function hatchedGrid(schedules: readonly Schedule[], step: number): Grid {
  return GRID_WEEKDAYS.map((weekday) =>
    Array.from({ length: gridRows(step) }, (_, row) =>
      schedules.some(
        (s) =>
          s.weekdays.includes(weekday) && s.start_minute < cellEnd(row, step) && s.end_minute > cellStart(row, step),
      ),
    ),
  )
}

const capitalize = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)

/** Nom accessible d'une cellule : « Mardi 9 h–9 h 30, indisponible » (« , horaire de cours » si hachurée). */
export function cellLabel({ day, row }: Cell, step: number, on: boolean, hatched = false): string {
  const params = {
    day: capitalize(formatWeekday(GRID_WEEKDAYS[day])),
    range: formatTimeRange(cellStart(row, step), cellEnd(row, step)),
    state: on ? t('app.pages.establishment.unavailability.on') : t('app.pages.establishment.unavailability.off'),
  }
  return hatched
    ? t('app.pages.establishment.unavailability.cellHatched', params)
    : t('app.pages.establishment.unavailability.cell', params)
}

/** Nombre de plages nommées dans le résumé ; au-delà, « + N ». */
const SUMMARY_SLOTS = 2

/** « Toujours disponible », ou « Indisponible : mar. 9 h–12 h, jeu. 14 h–16 h + 2 ». */
export function unavailabilitySummary(slots: readonly Slot[]): string {
  if (slots.length === 0) return t('app.pages.establishment.unavailability.always')
  const named = slots
    .slice(0, SUMMARY_SLOTS)
    .map((slot) => `${formatWeekday(slot.weekday, 'short')} ${formatTimeRange(slot.start_minute, slot.end_minute)}`)
    .join(', ')
  const more = slots.length - SUMMARY_SLOTS
  return more > 0
    ? t('app.pages.establishment.unavailability.summaryMore', { slots: named, more })
    : t('app.pages.establishment.unavailability.summary', { slots: named })
}
