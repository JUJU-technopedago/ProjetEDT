import { describe, expect, it } from 'vitest'
import {
  GRID_ROWS,
  UNAVAILABILITY_STEP_MINUTES,
  cellLabel,
  copyMonday,
  emptyGrid,
  fillRect,
  gridOf,
  hatchedGrid,
  isFullHour,
  moveCell,
  rectOf,
  sameGrid,
  slotsOf,
  toggleCell,
  unavailabilitySummary,
} from './unavailability'

const slot = (weekday: number, start_minute: number, end_minute: number) => ({ weekday, start_minute, end_minute })

describe('grille des indisponibilités (logique pure)', () => {
  it('lundi–samedi, 7 h–22 h, pas de 30 min : 30 lignes', () => {
    expect(UNAVAILABILITY_STEP_MINUTES).toBe(30)
    expect(GRID_ROWS).toBe(30)
    expect(emptyGrid()).toHaveLength(6)
    expect(isFullHour(0)).toBe(true)
    expect(isFullHour(1)).toBe(false)
  })

  it('plages ↔ cellules : aller-retour, plages continues regroupées', () => {
    const slots = [slot(2, 540, 720), slot(4, 840, 960), slot(6, 1290, 1320), slot(1, 420, 450)]
    const grid = gridOf(slots)

    expect(grid[1][4]).toBe(true)
    expect(grid[1][9]).toBe(true)
    expect(grid[1][10]).toBe(false)
    expect(slotsOf(grid)).toEqual([slot(1, 420, 450), slot(2, 540, 720), slot(4, 840, 960), slot(6, 1290, 1320)])
    expect(slotsOf(emptyGrid())).toEqual([])
  })

  it('deux plages séparées d’une cellule restent deux plages', () => {
    const grid = toggleCell(toggleCell(emptyGrid(), { day: 0, row: 0 }), { day: 0, row: 2 })
    expect(slotsOf(grid)).toEqual([slot(1, 420, 450), slot(1, 480, 510)])
  })

  it('rectangle sur plusieurs jours, quel que soit le sens du geste', () => {
    const rect = rectOf({ day: 3, row: 6 }, { day: 1, row: 4 })
    expect(rect).toEqual({ fromDay: 1, toDay: 3, fromRow: 4, toRow: 6 })

    const grid = fillRect(emptyGrid(), rect, true)
    expect(slotsOf(grid)).toEqual([slot(2, 540, 630), slot(3, 540, 630), slot(4, 540, 630)])
    expect(slotsOf(fillRect(grid, rectOf({ day: 2, row: 0 }, { day: 2, row: 29 }), false))).toEqual([
      slot(2, 540, 630),
      slot(4, 540, 630),
    ])
  })

  it('copier le lundi sur toute la semaine ; comparer deux grilles', () => {
    const monday = gridOf([slot(1, 420, 480), slot(3, 600, 660)])
    const copied = copyMonday(monday)

    expect(slotsOf(copied)).toEqual([1, 2, 3, 4, 5, 6].map((weekday) => slot(weekday, 420, 480)))
    expect(sameGrid(copied, monday)).toBe(false)
    expect(sameGrid(copyMonday(copied), copied)).toBe(true)
  })

  it('flèches bornées à la grille', () => {
    expect(moveCell({ day: 0, row: 0 }, 'ArrowUp')).toEqual({ day: 0, row: 0 })
    expect(moveCell({ day: 0, row: 0 }, 'ArrowLeft')).toEqual({ day: 0, row: 0 })
    expect(moveCell({ day: 5, row: 29 }, 'ArrowRight')).toEqual({ day: 5, row: 29 })
    expect(moveCell({ day: 5, row: 29 }, 'ArrowDown')).toEqual({ day: 5, row: 29 })
    expect(moveCell({ day: 1, row: 4 }, 'ArrowDown')).toEqual({ day: 1, row: 5 })
    expect(moveCell({ day: 1, row: 4 }, 'a')).toBeNull()
  })

  it('hachures : une cellule recoupe un créneau de type de cours', () => {
    const hatched = hatchedGrid([{ weekdays: [2, 7], start_minute: 545, end_minute: 600 }])

    expect(hatched[1][4]).toBe(true) // mardi 9 h–9 h 30 (recoupé à partir de 9 h 05)
    expect(hatched[1][5]).toBe(true) // 9 h 30–10 h
    expect(hatched[1][3]).toBe(false)
    expect(hatched[1][6]).toBe(false)
    expect(hatched[0][4]).toBe(false)
  })

  it('nom accessible d’une cellule', () => {
    expect(cellLabel({ day: 1, row: 4 }, true)).toBe('Mardi 9 h–9 h 30, indisponible')
    expect(cellLabel({ day: 1, row: 5 }, false)).toBe('Mardi 9 h 30–10 h, disponible')
    expect(cellLabel({ day: 5, row: 29 }, false, true)).toBe('Samedi 21 h 30–22 h, disponible, horaire de cours')
  })

  it('résumé : « Toujours disponible », deux plages, puis « + N »', () => {
    expect(unavailabilitySummary([])).toBe('Toujours disponible')
    expect(unavailabilitySummary([slot(2, 540, 720), slot(4, 840, 960)])).toBe(
      'Indisponible : mar. 9 h–12 h, jeu. 14 h–16 h',
    )
    expect(
      unavailabilitySummary([slot(1, 420, 450), slot(2, 540, 720), slot(4, 840, 960), slot(6, 1200, 1320)]),
    ).toBe('Indisponible : lun. 7 h–7 h 30, mar. 9 h–12 h + 2')
  })
})
