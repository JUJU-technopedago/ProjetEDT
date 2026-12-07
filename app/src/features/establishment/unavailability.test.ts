import { describe, expect, it } from 'vitest'
import {
  cellLabel,
  copyMonday,
  emptyGrid,
  fillRect,
  gridOf,
  gridRows,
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
    expect(gridRows(30)).toBe(30)
    expect(emptyGrid(30)).toHaveLength(6)
    expect(emptyGrid(30)[0]).toHaveLength(30)
    expect(isFullHour(0, 30)).toBe(true)
    expect(isFullHour(1, 30)).toBe(false)
  })

  it('pas de 1 h : 15 lignes, toutes à l’heure pleine, plages envoyées sur l’heure', () => {
    expect(gridRows(60)).toBe(15)
    expect(emptyGrid(60)[0]).toHaveLength(15)
    expect(isFullHour(1, 60)).toBe(true)
    const grid = fillRect(emptyGrid(60), rectOf({ day: 1, row: 2 }, { day: 1, row: 4 }), true)
    expect(slotsOf(grid, 60)).toEqual([slot(2, 540, 720)])
    expect(slotsOf(fillRect(grid, rectOf({ day: 5, row: 14 }, { day: 5, row: 14 }), true), 60)).toEqual([
      slot(2, 540, 720),
      slot(6, 1260, 1320),
    ])
    expect(gridOf([slot(2, 540, 720)], 60)[1].slice(1, 6)).toEqual([false, true, true, true, false])
    expect(moveCell({ day: 0, row: 14 }, 'ArrowDown', gridRows(60))).toEqual({ day: 0, row: 14 })
    expect(cellLabel({ day: 1, row: 2 }, 60, true)).toBe('Mardi 9 h–10 h, indisponible')
    expect(hatchedGrid([{ weekdays: [2], start_minute: 570, end_minute: 600 }], 60)[1].slice(1, 4)).toEqual([
      false,
      true,
      false,
    ])
  })

  it('plages ↔ cellules : aller-retour, plages continues regroupées', () => {
    const slots = [slot(2, 540, 720), slot(4, 840, 960), slot(6, 1290, 1320), slot(1, 420, 450)]
    const grid = gridOf(slots, 30)

    expect(grid[1][4]).toBe(true)
    expect(grid[1][9]).toBe(true)
    expect(grid[1][10]).toBe(false)
    expect(slotsOf(grid, 30)).toEqual([slot(1, 420, 450), slot(2, 540, 720), slot(4, 840, 960), slot(6, 1290, 1320)])
    expect(slotsOf(emptyGrid(30), 30)).toEqual([])
  })

  it('deux plages séparées d’une cellule restent deux plages', () => {
    const grid = toggleCell(toggleCell(emptyGrid(30), { day: 0, row: 0 }), { day: 0, row: 2 })
    expect(slotsOf(grid, 30)).toEqual([slot(1, 420, 450), slot(1, 480, 510)])
  })

  it('rectangle sur plusieurs jours, quel que soit le sens du geste', () => {
    const rect = rectOf({ day: 3, row: 6 }, { day: 1, row: 4 })
    expect(rect).toEqual({ fromDay: 1, toDay: 3, fromRow: 4, toRow: 6 })

    const grid = fillRect(emptyGrid(30), rect, true)
    expect(slotsOf(grid, 30)).toEqual([slot(2, 540, 630), slot(3, 540, 630), slot(4, 540, 630)])
    expect(slotsOf(fillRect(grid, rectOf({ day: 2, row: 0 }, { day: 2, row: 29 }), false), 30)).toEqual([
      slot(2, 540, 630),
      slot(4, 540, 630),
    ])
  })

  it('copier le lundi sur toute la semaine ; comparer deux grilles', () => {
    const monday = gridOf([slot(1, 420, 480), slot(3, 600, 660)], 30)
    const copied = copyMonday(monday)

    expect(slotsOf(copied, 30)).toEqual([1, 2, 3, 4, 5, 6].map((weekday) => slot(weekday, 420, 480)))
    expect(sameGrid(copied, monday)).toBe(false)
    expect(sameGrid(copyMonday(copied), copied)).toBe(true)
  })

  it('flèches bornées à la grille', () => {
    expect(moveCell({ day: 0, row: 0 }, 'ArrowUp', 30)).toEqual({ day: 0, row: 0 })
    expect(moveCell({ day: 0, row: 0 }, 'ArrowLeft', 30)).toEqual({ day: 0, row: 0 })
    expect(moveCell({ day: 5, row: 29 }, 'ArrowRight', 30)).toEqual({ day: 5, row: 29 })
    expect(moveCell({ day: 5, row: 29 }, 'ArrowDown', 30)).toEqual({ day: 5, row: 29 })
    expect(moveCell({ day: 1, row: 4 }, 'ArrowDown', 30)).toEqual({ day: 1, row: 5 })
    expect(moveCell({ day: 1, row: 4 }, 'a', 30)).toBeNull()
  })

  it('hachures : une cellule recoupe un créneau de type de cours', () => {
    const hatched = hatchedGrid([{ weekdays: [2, 7], start_minute: 545, end_minute: 600 }], 30)

    expect(hatched[1][4]).toBe(true) // mardi 9 h–9 h 30 (recoupé à partir de 9 h 05)
    expect(hatched[1][5]).toBe(true) // 9 h 30–10 h
    expect(hatched[1][3]).toBe(false)
    expect(hatched[1][6]).toBe(false)
    expect(hatched[0][4]).toBe(false)
  })

  it('nom accessible d’une cellule', () => {
    expect(cellLabel({ day: 1, row: 4 }, 30, true)).toBe('Mardi 9 h–9 h 30, indisponible')
    expect(cellLabel({ day: 1, row: 5 }, 30, false)).toBe('Mardi 9 h 30–10 h, disponible')
    expect(cellLabel({ day: 5, row: 29 }, 30, false, true)).toBe('Samedi 21 h 30–22 h, disponible, horaire de cours')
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
