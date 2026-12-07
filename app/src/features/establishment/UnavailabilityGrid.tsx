import { useEffect, useRef, useState, type CSSProperties, type KeyboardEvent, type PointerEvent } from 'react'
import { formatTime, formatWeekday } from '@/lib/format'
import { cn } from '@/lib/utils'
import {
  GRID_WEEKDAYS,
  type Cell,
  type Grid,
  cellLabel,
  cellStart,
  fillRect,
  gridRows,
  inRect,
  isFullHour,
  moveCell,
  rectOf,
  toggleCell,
} from './unavailability'

type Drag = { start: Cell; current: Cell; value: boolean }

/** Hachures des horaires de cours (repère, jamais seule porteuse d'information : voir le nom accessible). */
const HATCH_OFF: CSSProperties = {
  backgroundImage: 'repeating-linear-gradient(135deg, var(--unavailability-cell-border) 0 1px, transparent 1px 6px)',
}
const HATCH_ON: CSSProperties = {
  backgroundImage: 'repeating-linear-gradient(135deg, rgb(255 255 255 / 0.5) 0 1px, transparent 1px 6px)',
}

const sameCell = (a: Cell, b: Cell) => a.day === b.day && a.row === b.row

/**
 * Grille de la semaine (lundi–samedi, 7 h–22 h) : cellule cochée = indisponible. Une ligne
 * par pas de saisie `step` de l'établissement (30 lignes à 30 min, 15 à 1 h) ; `value` et
 * `hatched` ont ce nombre de lignes.
 *
 * Souris : glisser dessine un rectangle dont toutes les cellules prennent l'inverse de la
 * cellule de départ ; aperçu pendant le geste, appliqué au relâchement, `Échap` l'abandonne.
 * Un clic n'agit que sur une cellule. Clavier : une seule tabulation entre dans la grille,
 * flèches, `Espace` ; `Maj`+flèches étend une sélection rectangulaire que `Espace` inverse
 * d'après la cellule active.
 *
 * `onGestureChange` signale un geste en cours (glisser ou sélection) : `Échap` lui revient
 * alors, pas au panneau qui contient la grille.
 */
export function UnavailabilityGrid({
  step,
  value,
  onChange,
  hatched,
  label,
  onGestureChange,
}: {
  step: number
  value: Grid
  onChange: (grid: Grid) => void
  hatched?: Grid
  label: string
  onGestureChange?: (active: boolean) => void
}) {
  const table = useRef<HTMLTableElement>(null)
  const [active, setActiveState] = useState<Cell>({ day: 0, row: 0 })
  // Cellule active à jour avant le rendu : le focus posé par la grille n'est pas pris pour un focus extérieur.
  const activeRef = useRef(active)
  const setActive = (cell: Cell) => {
    activeRef.current = cell
    setActiveState(cell)
  }
  const [anchor, setAnchor] = useState<Cell | null>(null)
  const [drag, setDrag] = useState<Drag | null>(null)
  // Derniers états lus par les écouteurs de la fenêtre pendant le geste.
  const latest = useRef({ value, onChange, drag })
  useEffect(() => {
    latest.current = { value, onChange, drag }
  })

  const gesture = drag !== null || anchor !== null
  const onGestureChangeRef = useRef(onGestureChange)
  useEffect(() => {
    onGestureChangeRef.current = onGestureChange
  })
  useEffect(() => {
    onGestureChangeRef.current?.(gesture)
  }, [gesture])
  useEffect(() => () => onGestureChangeRef.current?.(false), [])

  const dragging = drag !== null
  useEffect(() => {
    if (!dragging) return
    // Relâché n'importe où : le rectangle est appliqué ; `Échap`, un geste interrompu
    // (`pointercancel`) ou la fenêtre qui perd le focus l'abandonnent sans rien appliquer.
    const release = () => {
      const { drag: current, value: grid, onChange: change } = latest.current
      if (current) change(fillRect(grid, rectOf(current.start, current.current), current.value))
      setDrag(null)
    }
    const escape = (event: globalThis.KeyboardEvent) => {
      if (event.key === 'Escape') setDrag(null)
    }
    const abandon = () => setDrag(null)
    // Toucher et stylet : la cellule de départ capture implicitement le pointeur, aucun
    // `pointerenter` n'arrive ailleurs ; la cellule sous le pointeur est retrouvée par position.
    const move = (event: globalThis.PointerEvent) => {
      const target = document.elementFromPoint?.(event.clientX, event.clientY)?.closest<HTMLElement>('[data-day][data-row]')
      if (!target || !table.current?.contains(target)) return
      handlePointerEnter({ day: Number(target.dataset.day), row: Number(target.dataset.row) })
    }
    window.addEventListener('pointermove', move)
    window.addEventListener('pointerup', release)
    window.addEventListener('keydown', escape)
    window.addEventListener('pointercancel', abandon)
    window.addEventListener('blur', abandon)
    return () => {
      window.removeEventListener('pointermove', move)
      window.removeEventListener('pointerup', release)
      window.removeEventListener('keydown', escape)
      window.removeEventListener('pointercancel', abandon)
      window.removeEventListener('blur', abandon)
    }
  }, [dragging])

  const focusCell = (cell: Cell) =>
    table.current?.querySelector<HTMLElement>(`[data-day="${cell.day}"][data-row="${cell.row}"]`)?.focus()

  function handlePointerDown(cell: Cell, event: PointerEvent<HTMLElement>) {
    if (event.button !== 0) return
    // Pas de sélection de texte pendant le glisser ; le focus suit la cellule.
    event.preventDefault()
    setActive(cell)
    setAnchor(null)
    focusCell(cell)
    setDrag({ start: cell, current: cell, value: !value[cell.day][cell.row] })
  }

  /** Focus posé sur une autre cellule (souris, lecteur d'écran) : elle devient la cellule active. */
  function handleFocus(cell: Cell) {
    if (sameCell(cell, activeRef.current)) return
    setActive(cell)
    setAnchor(null)
  }

  function handlePointerEnter(cell: Cell) {
    setDrag((current) => (current && !sameCell(current.current, cell) ? { ...current, current: cell } : current))
  }

  function handleKeyDown(event: KeyboardEvent<HTMLElement>) {
    const next = moveCell(active, event.key, gridRows(step))
    if (next) {
      event.preventDefault()
      setAnchor(event.shiftKey ? (anchor ?? active) : null)
      setActive(next)
      focusCell(next)
    } else if (event.key === ' ') {
      event.preventDefault()
      onChange(
        anchor ? fillRect(value, rectOf(anchor, active), !value[active.day][active.row]) : toggleCell(value, active),
      )
      setAnchor(null)
    } else if (event.key === 'Escape' && anchor) {
      setAnchor(null)
    }
  }

  const preview = drag ? rectOf(drag.start, drag.current) : null
  const selection = anchor ? rectOf(anchor, active) : null

  return (
    <table
      ref={table}
      role="grid"
      aria-label={label}
      aria-multiselectable="true"
      // Focus sorti de la grille : la sélection `Maj`+flèches est abandonnée (`Échap` revient au panneau).
      onBlur={(event) => {
        if (!(event.relatedTarget instanceof Node && event.currentTarget.contains(event.relatedTarget))) setAnchor(null)
      }}
      className="w-full table-fixed border-collapse select-none typo-table"
    >
      <thead>
        <tr>
          <td className="w-12" />
          {GRID_WEEKDAYS.map((weekday) => (
            <th key={weekday} scope="col" className="pb-1 text-center typo-label">
              <abbr title={formatWeekday(weekday)} className="no-underline">
                {formatWeekday(weekday, 'short')}
              </abbr>
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {Array.from({ length: gridRows(step) }, (_, row) => (
          <tr key={row}>
            <th scope="row" className="pr-1 text-right align-top typo-label leading-none text-muted-foreground">
              {isFullHour(row, step) ? (
                formatTime(cellStart(row, step))
              ) : (
                <span className="sr-only">{formatTime(cellStart(row, step))}</span>
              )}
            </th>
            {GRID_WEEKDAYS.map((_weekday, day) => {
              const cell = { day, row }
              const previewed = preview !== null && inRect(preview, cell)
              const on = previewed && drag ? drag.value : value[day][row]
              const isHatched = hatched?.[day][row] ?? false
              const selected = selection !== null && inRect(selection, cell)
              return (
                <td
                  key={day}
                  role="gridcell"
                  data-day={day}
                  data-row={row}
                  data-preview={previewed || undefined}
                  tabIndex={sameCell(cell, active) ? 0 : -1}
                  aria-label={cellLabel(cell, step, on, isHatched)}
                  aria-selected={selected}
                  onPointerDown={(event) => handlePointerDown(cell, event)}
                  onPointerEnter={() => handlePointerEnter(cell)}
                  onKeyDown={handleKeyDown}
                  onFocus={() => handleFocus(cell)}
                  style={isHatched ? (on ? HATCH_ON : HATCH_OFF) : undefined}
                  className={cn(
                    'h-5 cursor-pointer touch-none border border-unavailability-cell-border p-0 outline-none',
                    'focus-visible:ring-2 focus-visible:ring-active-cell-ring focus-visible:ring-inset',
                    isFullHour(row, step) && 'border-t-2 border-t-foreground/60',
                    on
                      ? 'unavailability-cell-on bg-unavailability-cell'
                      : 'unavailability-cell-off bg-background',
                    isHatched && 'unavailability-cell-hatched',
                    (previewed || selected) && 'ring-2 ring-active-cell-ring ring-inset',
                    previewed && 'opacity-80',
                  )}
                />
              )
            })}
          </tr>
        ))}
      </tbody>
    </table>
  )
}
