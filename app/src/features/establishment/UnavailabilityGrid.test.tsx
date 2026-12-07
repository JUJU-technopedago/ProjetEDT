import { act, fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { UnavailabilityGrid } from './UnavailabilityGrid'
import { type Grid, emptyGrid, gridOf, hatchedGrid, slotsOf } from './unavailability'

type Slot = { weekday: number; start_minute: number; end_minute: number }
const slot = (weekday: number, start_minute: number, end_minute: number): Slot => ({ weekday, start_minute, end_minute })

/** Grille avec son état ; `changes` reçoit chaque grille transmise par `onChange`. */
function renderGrid(initial: Slot[] = [], { hatched, step = 30 }: { hatched?: Grid; step?: number } = {}) {
  const changes = vi.fn<(grid: Grid) => void>()
  const gestures = vi.fn<(active: boolean) => void>()
  function Harness() {
    const [grid, setGrid] = useState<Grid>(initial.length ? gridOf(initial, step) : emptyGrid(step))
    return (
      <>
        <button type="button">avant</button>
        <UnavailabilityGrid
          step={step}
          value={grid}
          onChange={(next) => {
            changes(next)
            setGrid(next)
          }}
          hatched={hatched}
          label="Indisponibilités de la semaine"
          onGestureChange={gestures}
        />
        <button type="button">après</button>
      </>
    )
  }
  render(<Harness />)
  const last = () => slotsOf(changes.mock.lastCall?.[0] ?? emptyGrid(step), step)
  return { changes, gestures, last }
}

const cell = (name: string) => screen.getByRole('gridcell', { name: new RegExp(`^${name}, `) })
const state = (name: string) => (cell(name).className.includes('unavailability-cell-on') ? 'on' : 'off')

describe('UnavailabilityGrid', () => {
  it('cellules nommées « Mardi 9 h–9 h 30, disponible », six jours et trente lignes', () => {
    renderGrid([slot(2, 540, 570)])

    expect(screen.getAllByRole('gridcell')).toHaveLength(180)
    expect(cell('Mardi 9 h–9 h 30').getAttribute('aria-label')).toBe('Mardi 9 h–9 h 30, indisponible')
    expect(cell('Mardi 9 h–9 h 30').className).toContain('unavailability-cell-on')
    expect(cell('Mardi 9 h 30–10 h').getAttribute('aria-label')).toBe('Mardi 9 h 30–10 h, disponible')
    expect(cell('Mardi 9 h 30–10 h').className).toContain('unavailability-cell-off')
    expect(screen.getAllByRole('columnheader').map((header) => header.textContent)).toEqual([
      'lun.',
      'mar.',
      'mer.',
      'jeu.',
      'ven.',
      'sam.',
    ])
  })

  it('pas de 1 h : quinze lignes (7 h–8 h … 21 h–22 h), un glisser envoie des plages sur l’heure', async () => {
    const { last } = renderGrid([], { step: 60 })
    const user = userEvent.setup()

    expect(screen.getAllByRole('gridcell')).toHaveLength(90)
    expect(cell('Lundi 7 h–8 h').getAttribute('aria-label')).toBe('Lundi 7 h–8 h, disponible')
    expect(cell('Samedi 21 h–22 h')).toBeTruthy()
    expect(screen.queryByRole('gridcell', { name: /^Lundi 9 h–9 h 30, / })).toBeNull()

    await user.pointer([
      { keys: '[MouseLeft>]', target: cell('Lundi 9 h–10 h') },
      { target: cell('Mardi 11 h–12 h') },
      { keys: '[/MouseLeft]', target: cell('Mardi 11 h–12 h') },
    ])

    expect(last()).toEqual([slot(1, 540, 720), slot(2, 540, 720)])
  })

  it('heures pleines : trait plus marqué', () => {
    renderGrid()
    expect(cell('Lundi 9 h–9 h 30').className).toContain('border-t-2')
    expect(cell('Lundi 9 h 30–10 h').className).not.toContain('border-t-2')
  })

  it('glisser en zone sur plusieurs jours : aperçu, puis tout coché au relâchement', async () => {
    const { changes, gestures, last } = renderGrid()
    const user = userEvent.setup()

    await user.pointer([
      { keys: '[MouseLeft>]', target: cell('Lundi 9 h–9 h 30') },
      { target: cell('Mercredi 10 h–10 h 30') },
    ])

    // Aperçu du rectangle, rien n'est encore appliqué.
    expect(changes).not.toHaveBeenCalled()
    expect(gestures).toHaveBeenLastCalledWith(true)
    expect(cell('Mardi 9 h 30–10 h').dataset.preview).toBe('true')
    expect(cell('Mardi 9 h 30–10 h').getAttribute('aria-label')).toBe('Mardi 9 h 30–10 h, indisponible')
    expect(cell('Jeudi 9 h 30–10 h').dataset.preview).toBeUndefined()

    await user.pointer({ keys: '[/MouseLeft]', target: cell('Mercredi 10 h–10 h 30') })

    expect(changes).toHaveBeenCalledTimes(1)
    expect(last()).toEqual([slot(1, 540, 630), slot(2, 540, 630), slot(3, 540, 630)])
    expect(cell('Mardi 9 h 30–10 h').dataset.preview).toBeUndefined()
    expect(gestures).toHaveBeenLastCalledWith(false)
  })

  it('toucher : glisser par pointermove (capture implicite), le rectangle est appliqué ; un appui seul agit sur une cellule', async () => {
    const { changes, last } = renderGrid()
    // Cellule « sous le doigt » : position simulée (jsdom n'a pas de mise en page).
    let under: Element | null = null
    const original = document.elementFromPoint
    document.elementFromPoint = () => under
    const move = (target: Element) => {
      under = target
      act(() => {
        window.dispatchEvent(new MouseEvent('pointermove', { clientX: 1, clientY: 1 }))
      })
    }
    try {
      expect(cell('Lundi 9 h–9 h 30').className).toContain('touch-none')
      fireEvent.pointerDown(cell('Lundi 9 h–9 h 30'), { button: 0, pointerType: 'touch' })
      move(cell('Mardi 9 h 30–10 h'))
      move(cell('Mercredi 10 h–10 h 30'))
      expect(cell('Mardi 9 h 30–10 h').dataset.preview).toBe('true')
      act(() => {
        window.dispatchEvent(new Event('pointerup'))
      })

      expect(changes).toHaveBeenCalledTimes(1)
      expect(last()).toEqual([slot(1, 540, 630), slot(2, 540, 630), slot(3, 540, 630)])

      // Appui sans déplacement : une seule cellule.
      fireEvent.pointerDown(cell('Samedi 21 h 30–22 h'), { button: 0, pointerType: 'touch' })
      act(() => {
        window.dispatchEvent(new Event('pointerup'))
      })
      expect(last()).toEqual([slot(1, 540, 630), slot(2, 540, 630), slot(3, 540, 630), slot(6, 1290, 1320)])
    } finally {
      document.elementFromPoint = original
    }
  })

  it('glisser depuis une cellule cochée : le rectangle est vidé', async () => {
    const { last } = renderGrid([slot(1, 420, 720), slot(2, 420, 720), slot(3, 420, 720)])
    const user = userEvent.setup()

    await user.pointer([
      { keys: '[MouseLeft>]', target: cell('Mardi 10 h–10 h 30') },
      { target: cell('Mercredi 8 h–8 h 30') },
      { keys: '[/MouseLeft]', target: cell('Mercredi 8 h–8 h 30') },
    ])

    expect(last()).toEqual([slot(1, 420, 720), slot(2, 420, 480), slot(2, 630, 720), slot(3, 420, 480), slot(3, 630, 720)])
  })

  it('le rectangle prend l’inverse de la cellule de départ, même sur des cellules déjà cochées', async () => {
    const { last } = renderGrid([slot(2, 480, 510)])
    const user = userEvent.setup()

    await user.pointer([
      { keys: '[MouseLeft>]', target: cell('Lundi 7 h 30–8 h') },
      { target: cell('Mardi 8 h 30–9 h') },
      { keys: '[/MouseLeft]', target: cell('Mardi 8 h 30–9 h') },
    ])

    expect(last()).toEqual([slot(1, 450, 540), slot(2, 450, 540)])
  })

  it('Échap pendant le geste : abandonné, rien ne change', async () => {
    const { changes, gestures } = renderGrid()
    const user = userEvent.setup()

    await user.pointer([
      { keys: '[MouseLeft>]', target: cell('Lundi 9 h–9 h 30') },
      { target: cell('Mardi 10 h–10 h 30') },
    ])
    await user.keyboard('{Escape}')
    expect(cell('Mardi 9 h 30–10 h').dataset.preview).toBeUndefined()
    await user.pointer({ keys: '[/MouseLeft]', target: cell('Mardi 10 h–10 h 30') })

    expect(changes).not.toHaveBeenCalled()
    expect(state('Mardi 9 h 30–10 h')).toBe('off')
    expect(gestures).toHaveBeenLastCalledWith(false)
  })

  it('un clic n’agit que sur une cellule', async () => {
    const { last } = renderGrid([slot(4, 600, 660)])
    const user = userEvent.setup()

    await user.click(cell('Jeudi 10 h–10 h 30'))
    expect(last()).toEqual([slot(4, 630, 660)])
    await user.click(cell('Samedi 21 h 30–22 h'))
    expect(last()).toEqual([slot(4, 630, 660), slot(6, 1290, 1320)])
    expect(document.activeElement).toBe(cell('Samedi 21 h 30–22 h'))
  })

  it('clavier : une seule tabulation, flèches, Espace', async () => {
    const { last } = renderGrid()
    const user = userEvent.setup()

    expect(screen.getAllByRole('gridcell').filter((element) => element.tabIndex === 0)).toHaveLength(1)
    await user.click(screen.getByRole('button', { name: 'avant' }))
    await user.tab()
    expect(document.activeElement).toBe(cell('Lundi 7 h–7 h 30'))

    await user.keyboard('{ArrowRight}{ArrowDown}{ArrowDown}{ArrowDown}{ArrowDown} ')
    expect(document.activeElement).toBe(cell('Mardi 9 h–9 h 30'))
    expect(last()).toEqual([slot(2, 540, 570)])
    await user.keyboard(' ')
    expect(last()).toEqual([])

    await user.tab()
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'après' }))
    await user.tab({ shift: true })
    expect(document.activeElement).toBe(cell('Mardi 9 h–9 h 30'))
  })

  it('Maj+flèches : sélection rectangulaire, Espace lui donne l’inverse de la cellule active', async () => {
    const { last, gestures } = renderGrid([slot(3, 600, 630)])
    const user = userEvent.setup()
    cell('Mardi 9 h–9 h 30').focus()

    await user.keyboard('{Shift>}{ArrowRight}{ArrowDown}{ArrowDown}{/Shift}')

    expect(document.activeElement).toBe(cell('Mercredi 10 h–10 h 30'))
    expect(gestures).toHaveBeenLastCalledWith(true)
    const selected = screen.getAllByRole('gridcell').filter((element) => element.getAttribute('aria-selected') === 'true')
    expect(selected.map((element) => element.getAttribute('aria-label'))).toEqual([
      'Mardi 9 h–9 h 30, disponible',
      'Mercredi 9 h–9 h 30, disponible',
      'Mardi 9 h 30–10 h, disponible',
      'Mercredi 9 h 30–10 h, disponible',
      'Mardi 10 h–10 h 30, disponible',
      'Mercredi 10 h–10 h 30, indisponible',
    ])

    // Cellule active cochée : toute la sélection est vidée.
    await user.keyboard(' ')
    expect(last()).toEqual([])
    expect(screen.getAllByRole('gridcell').some((element) => element.getAttribute('aria-selected') === 'true')).toBe(false)

    // Nouvelle sélection depuis une cellule vide : tout est coché.
    await user.keyboard('{Shift>}{ArrowLeft}{ArrowUp}{/Shift} ')
    expect(last()).toEqual([slot(2, 570, 630), slot(3, 570, 630)])
    expect(gestures).toHaveBeenLastCalledWith(false)
  })

  it('focus sorti de la grille : la sélection Maj+flèches est abandonnée', async () => {
    const { changes, gestures } = renderGrid()
    const user = userEvent.setup()
    cell('Lundi 7 h–7 h 30').focus()

    await user.keyboard('{Shift>}{ArrowRight}{ArrowDown}{/Shift}')
    expect(gestures).toHaveBeenLastCalledWith(true)
    await user.tab()

    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'après' }))
    expect(gestures).toHaveBeenLastCalledWith(false)
    expect(screen.getAllByRole('gridcell').some((element) => element.getAttribute('aria-selected') === 'true')).toBe(false)
    expect(changes).not.toHaveBeenCalled()
  })

  it.each(['pointercancel', 'blur'])('glisser interrompu (%s) : abandonné, rien n’est appliqué ensuite', async (type) => {
    const { changes, gestures } = renderGrid()
    const user = userEvent.setup()

    await user.pointer([
      { keys: '[MouseLeft>]', target: cell('Lundi 9 h–9 h 30') },
      { target: cell('Mardi 10 h–10 h 30') },
    ])
    act(() => {
      window.dispatchEvent(new Event(type))
    })
    expect(cell('Mardi 9 h 30–10 h').dataset.preview).toBeUndefined()
    expect(gestures).toHaveBeenLastCalledWith(false)
    act(() => {
      window.dispatchEvent(new Event('pointerup'))
    })

    expect(changes).not.toHaveBeenCalled()
    expect(state('Lundi 9 h–9 h 30')).toBe('off')
  })

  it('flèche sans Maj : la sélection est abandonnée', async () => {
    const { changes } = renderGrid()
    const user = userEvent.setup()
    cell('Lundi 7 h–7 h 30').focus()

    await user.keyboard('{Shift>}{ArrowDown}{/Shift}{ArrowRight} ')

    expect(slotsOf(changes.mock.lastCall![0], 30)).toEqual([slot(2, 450, 480)])
  })

  it('hachures des horaires de cours, nommées « horaire de cours »', () => {
    renderGrid([slot(2, 540, 570)], { hatched: hatchedGrid([{ weekdays: [2], start_minute: 540, end_minute: 600 }], 30) })

    expect(cell('Mardi 9 h–9 h 30').getAttribute('aria-label')).toBe('Mardi 9 h–9 h 30, indisponible, horaire de cours')
    expect(cell('Mardi 9 h–9 h 30').className).toContain('unavailability-cell-hatched')
    expect(cell('Mardi 9 h 30–10 h').getAttribute('aria-label')).toBe('Mardi 9 h 30–10 h, disponible, horaire de cours')
    expect(cell('Mardi 10 h–10 h 30').className).not.toContain('unavailability-cell-hatched')
    expect(cell('Lundi 9 h–9 h 30').className).not.toContain('unavailability-cell-hatched')
  })
})
