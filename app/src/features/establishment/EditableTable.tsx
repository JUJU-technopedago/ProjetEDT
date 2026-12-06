import { EllipsisIcon, Trash2Icon } from 'lucide-react'
import { useEffect, useId, useRef, useState, type FocusEvent, type KeyboardEvent, type ReactNode } from 'react'
import { toast } from 'sonner'
import { ApiRequestError, isApiError } from '@/api/client'
import { Button } from '@/components/ui/button'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { t } from '@/i18n'
import { formatWeekday } from '@/lib/format'
import { cn } from '@/lib/utils'
import { codeText, refusal } from './establishment-api'
import { LEVELS, cycleLevel, levelLabel, levelPillClass, parseLevels } from './levels'

/** Valeurs saisies d'une ligne, par colonne (texte brut, jamais validé ici). */
export type Draft = Record<string, string>

/**
 * Colonne saisie. Genres de cellule (valeur du brouillon toujours en texte) :
 * - `text` : champ texte ;
 * - `days` : six boutons bascule lundi–samedi, valeur « 1,2,5 » (jours ISO triés) ;
 * - `time` : `input type="time"`, valeur « 09:00 » ;
 * - `number` : champ numérique (décimales acceptées), suivi de `suffix` (« semaines ») ;
 * - `levels` : six pastilles A1–C2 à trois états, valeur « A1,A2,B1* » (`*` = préféré).
 */
export type EditableFieldColumn<D extends Draft> = {
  key: keyof D & string
  header: string
  kind: 'text' | 'days' | 'time' | 'number' | 'levels'
  /** Nom accessible de la colonne s'il diffère de l'en-tête (unité, par exemple). */
  label?: string
  suffix?: string
  className?: string
}

/** Colonne en lecture seule, calculée depuis la ligne enregistrée et sa saisie en cours. */
export type EditableDisplayColumn<R, D extends Draft> = {
  key: string
  header: string
  kind: 'display'
  className?: string
  render: (cell: { row: R | undefined; draft: D; dirty: boolean }) => ReactNode
}

export type EditableColumn<D extends Draft, R = unknown> = EditableFieldColumn<D> | EditableDisplayColumn<R, D>

const isField = <D extends Draft, R>(column: EditableColumn<D, R>): column is EditableFieldColumn<D> =>
  column.kind !== 'display'

/** Jours ISO proposés : lundi (1) à samedi (6). */
const WEEKDAYS = [1, 2, 3, 4, 5, 6] as const

const parseDays = (value: string) => new Set(value.split(',').filter(Boolean).map(Number))

function toggleDay(value: string, day: number): string {
  const days = parseDays(value)
  if (days.has(day)) days.delete(day)
  else days.add(day)
  return [...days].sort((a, b) => a - b).join(',')
}

/**
 * Cellule Jours : une barre d'outils (`role="toolbar"`) à un seul arrêt de tabulation ; flèches gauche/droite d'un jour
 * à l'autre, `Espace` bascule le jour, `Entrée` et `Échap` gardent leur rôle de ligne.
 */
function DaysCell({
  value,
  label,
  invalid,
  describedBy,
  onChange,
  onKeyDown,
  register,
}: {
  value: string
  label: string
  invalid: boolean
  describedBy: string | undefined
  onChange: (value: string) => void
  onKeyDown: (event: KeyboardEvent<HTMLElement>) => void
  register: (element: HTMLElement | null) => void
}) {
  const [active, setActive] = useState(0)
  const buttons = useRef<(HTMLButtonElement | null)[]>([])
  const selected = parseDays(value)

  function handleKeyDown(index: number, event: KeyboardEvent<HTMLButtonElement>) {
    const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0
    if (step === 0) {
      onKeyDown(event)
      return
    }
    event.preventDefault()
    const next = (index + step + WEEKDAYS.length) % WEEKDAYS.length
    setActive(next)
    buttons.current[next]?.focus()
  }

  return (
    <div
      role="toolbar"
      aria-label={label}
      aria-invalid={invalid ? true : undefined}
      aria-describedby={describedBy}
      className="flex gap-1"
    >
      {WEEKDAYS.map((day, index) => {
        const pressed = selected.has(day)
        return (
          <button
            key={day}
            type="button"
            ref={(element) => {
              buttons.current[index] = element
              if (index === active) register(element)
            }}
            tabIndex={index === active ? 0 : -1}
            aria-pressed={pressed}
            aria-label={formatWeekday(day)}
            onClick={() => onChange(toggleDay(value, day))}
            onFocus={() => setActive(index)}
            onKeyDown={(event) => handleKeyDown(index, event)}
            className={cn(
              'size-7 rounded-md border text-xs font-medium outline-none focus-visible:ring-[3px] focus-visible:ring-ring',
              pressed ? 'border-primary bg-primary text-primary-foreground' : 'bg-background hover:bg-accent',
              invalid && 'border-destructive',
            )}
          >
            <span aria-hidden="true">{formatWeekday(day, 'narrow')}</span>
          </button>
        )
      })}
    </div>
  )
}

/**
 * Cellule Niveaux : barre d'outils à un seul arrêt de tabulation ; un clic ou `Espace` fait
 * passer la pastille de non autorisé à autorisé, puis préféré, puis non autorisé. Flèches
 * gauche/droite d'une pastille à l'autre ; `Entrée` et `Échap` gardent leur rôle de ligne.
 */
function LevelsCell({
  value,
  label,
  invalid,
  describedBy,
  onChange,
  onKeyDown,
  register,
}: {
  value: string
  label: string
  invalid: boolean
  describedBy: string | undefined
  onChange: (value: string) => void
  onKeyDown: (event: KeyboardEvent<HTMLElement>) => void
  register: (element: HTMLElement | null) => void
}) {
  const [active, setActive] = useState(0)
  const buttons = useRef<(HTMLButtonElement | null)[]>([])
  const states = parseLevels(value)

  function handleKeyDown(index: number, event: KeyboardEvent<HTMLButtonElement>) {
    const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0
    if (step === 0) {
      onKeyDown(event)
      return
    }
    event.preventDefault()
    const next = (index + step + LEVELS.length) % LEVELS.length
    setActive(next)
    buttons.current[next]?.focus()
  }

  return (
    <div
      role="toolbar"
      aria-label={label}
      aria-invalid={invalid ? true : undefined}
      aria-describedby={describedBy}
      className="flex gap-1"
    >
      {LEVELS.map((level, index) => {
        const state = states[level]
        return (
          <button
            key={level}
            type="button"
            ref={(element) => {
              buttons.current[index] = element
              if (index === active) register(element)
            }}
            tabIndex={index === active ? 0 : -1}
            aria-label={levelLabel(level, state)}
            data-state={state}
            onClick={() => onChange(cycleLevel(value, level))}
            onFocus={() => setActive(index)}
            onKeyDown={(event) => handleKeyDown(index, event)}
            className={cn(
              levelPillClass(state),
              'outline-none focus-visible:ring-[3px] focus-visible:ring-ring',
              state !== 'preferred' && 'hover:bg-accent',
              invalid && state === 'off' && 'border-destructive',
            )}
          >
            <span aria-hidden="true">
              {level}
              {state === 'preferred' && '★'}
            </span>
          </button>
        )
      })}
    </div>
  )
}

/** Action du menu d'une ligne (« ⋯ ») ; la choisir abandonne la saisie en cours de la ligne. */
export type RowAction<R> = { label: string; onSelect: (row: R) => void }

type RowKey = number | 'new'

type CellError = { field: string; text: string }

const NEW: RowKey = 'new'

/**
 * Tableau de configuration « comme Excel » (UX-DR11) : chaque cellule est un champ.
 *
 * - `Tab` passe à la cellule suivante ; quitter une ligne modifiée l'enregistre.
 * - `Entrée` enregistre la ligne puis ouvre une ligne vide en dessous.
 * - `Échap` rétablit la ligne (une ligne neuve disparaît), sans requête.
 * - Succès : « ✓ Enregistré » sur la ligne. Refus (422) : la ligne reste en édition, l'erreur
 *   s'écrit sous la cellule. Échec réseau : Toast commun (posé par l'appelant), saisie gardée.
 *
 * Les lignes gardent leur place pendant la saisie (une ligne ajoutée reste en bas) ; l'ordre
 * du serveur reprend au prochain affichage. Les règles sont toutes évaluées par le serveur.
 */
export function EditableTable<R extends { id: number }, D extends Draft>({
  rows,
  columns,
  toDraft,
  emptyDraft,
  fieldOfCode = {},
  columnOfField = {},
  onCreate,
  onUpdate,
  onDelete,
  rowLabel,
  deleteLabel,
  rowMenu,
  caption,
  addLabel,
  emptyText,
  emptyAddLabel,
}: {
  rows: readonly R[]
  columns: readonly EditableColumn<D, R>[]
  toDraft: (row: R) => D
  emptyDraft: D
  /** Colonne visée par chaque code de refus (si le refus ne porte pas `params.field`) ; sinon la première. */
  fieldOfCode?: Record<string, keyof D & string>
  /** Colonne d'un champ refusé (`params.field`) qui n'a pas de colonne du même nom. */
  columnOfField?: Record<string, keyof D & string>
  /** Crée la ligne ; rejette avec `ApiRequestError` en cas d'échec. */
  onCreate: (draft: D) => Promise<R>
  onUpdate: (row: R, draft: D) => Promise<R>
  /** Bouton Supprimer de chaque ligne enregistrée (sans effet si `rowMenu` est donné). */
  onDelete?: (row: R) => void
  /** Nom de la ligne enregistrée (« Salle 3 »), pour les noms accessibles. */
  rowLabel: (row: R) => string
  deleteLabel?: (row: R) => string
  /** Menu « ⋯ » de chaque ligne enregistrée, à la place du bouton Supprimer. */
  rowMenu?: { label: (row: R) => string; actions: (row: R) => RowAction<R>[] }
  caption: string
  addLabel: string
  emptyText: string
  emptyAddLabel: string
}) {
  const id = useId()
  // Ordre d'affichage figé à l'ouverture ; une ligne créée ici s'ajoute en bas.
  const [order, setOrder] = useState<number[]>(() => rows.map((row) => row.id))
  const [drafts, setDrafts] = useState<Partial<Record<RowKey, D>>>({})
  // Saisie la plus récente, lue au retour d'un enregistrement (l'utilisateur a pu continuer).
  const latestDrafts = useRef(drafts)
  useEffect(() => {
    latestDrafts.current = drafts
  }, [drafts])
  // Lignes dont la suppression est demandée : la sortie de ligne ne les enregistre pas.
  const dropped = useRef(new Set<RowKey>())
  const [newRow, setNewRow] = useState(false)
  const [errors, setErrors] = useState<Partial<Record<RowKey, CellError>>>({})
  const [savedKey, setSavedKey] = useState<RowKey | null>(null)
  const saving = useRef(new Set<RowKey>())
  const inputs = useRef(new Map<string, HTMLElement>())
  // Cellule à focaliser dès qu'elle existe (ligne neuve rendue au prochain affichage).
  const pendingFocus = useRef<string | null>(null)

  const byId = new Map(rows.map((row) => [row.id, row]))
  const known = new Set(order)
  const ordered = [
    ...order.flatMap((rowId) => {
      const row = byId.get(rowId)
      return row ? [row] : []
    }),
    // Lignes apparues ailleurs (autre onglet, « Annuler » d'une suppression) : en bas.
    ...rows.filter((row) => !known.has(row.id)),
  ]

  useEffect(() => {
    const element = pendingFocus.current ? inputs.current.get(pendingFocus.current) : undefined
    if (!element) return
    pendingFocus.current = null
    element.focus()
  })

  function requestFocus(key: RowKey, field: string) {
    const ref = `${key}:${field}`
    const element = inputs.current.get(ref)
    if (element) element.focus()
    else pendingFocus.current = ref
  }

  const fields = columns.filter(isField)
  const firstField = fields[0].key
  const rowOf = (key: RowKey) => (typeof key === 'number' ? byId.get(key) : undefined)
  const savedDraft = (key: RowKey) => {
    const row = rowOf(key)
    return row ? toDraft(row) : emptyDraft
  }
  const draftOf = (key: RowKey) => drafts[key] ?? savedDraft(key)
  const sameDraft = (a: D, b: D) => fields.every((column) => a[column.key] === b[column.key])
  const isDirty = (key: RowKey) => drafts[key] !== undefined && !sameDraft(drafts[key], savedDraft(key))
  const neverFilled = (draft: D) => fields.every((column) => draft[column.key] === '')

  function forget<T>(record: Partial<Record<RowKey, T>>, key: RowKey) {
    const next = { ...record }
    delete next[key]
    return next
  }

  function openNewRow() {
    setNewRow(true)
    requestFocus(NEW, firstField)
  }

  function cancel(key: RowKey) {
    setDrafts((current) => forget(current, key))
    setErrors((current) => forget(current, key))
    if (key === NEW) setNewRow(false)
  }

  /**
   * Reste saisi après `sent` : la suite du texte envoyé, ou toute la saisie si elle a changé
   * (cellules non texte : la valeur si elle a changé, sinon rien).
   */
  function leftover(current: D, sent: D): D {
    const next = { ...current }
    for (const column of fields) {
      const value = current[column.key]
      const before = sent[column.key]
      const rest =
        column.kind === 'text' ? (value.startsWith(before) ? value.slice(before.length) : value) : value === before ? '' : value
      next[column.key] = rest as D[keyof D & string]
    }
    return next
  }

  /**
   * Enregistre la ligne si elle a changé ; `true` si elle est enregistrée (ou inchangée).
   * `focusOnRefusal` (Entrée) ramène le focus sur la cellule refusée ; jamais après une
   * sortie de ligne.
   */
  async function save(key: RowKey, focusOnRefusal = false): Promise<boolean> {
    if (saving.current.has(key) || dropped.current.has(key)) return false
    const draft = draftOf(key)
    const row = rowOf(key)
    if (key !== NEW && !isDirty(key)) return true
    if (key !== NEW && !row) return false
    saving.current.add(key)
    try {
      const result = row ? await onUpdate(row, draft) : await onCreate(draft)
      const latest = latestDrafts.current[key]
      const changedSince = latest !== undefined && !sameDraft(latest, draft)
      setErrors((current) => forget(current, key))
      if (key === NEW) {
        if (changedSince && latest) {
          // Texte tapé pendant l'envoi : il ouvre la ligne neuve suivante.
          const rest = leftover(latest, draft)
          setDrafts((current) => ({ ...current, [NEW]: rest }))
        } else {
          setDrafts((current) => forget(current, NEW))
          setNewRow(false)
        }
        setOrder((current) => [...current, result.id])
        setSavedKey(result.id)
      } else {
        if (!changedSince) setDrafts((current) => forget(current, key))
        setSavedKey(key)
      }
      return true
    } catch (error) {
      const failure = refusal(error)
      if (failure) {
        const refused = failure.params.field
        const named =
          fields.find((column) => column.key === refused)?.key ??
          (typeof refused === 'string' ? columnOfField[refused] : undefined)
        const field = named ?? fieldOfCode[failure.code] ?? firstField
        setErrors((current) => ({ ...current, [key]: { field, text: codeText(failure.code, failure.params) } }))
        if (focusOnRefusal) requestFocus(key, field)
      } else if (error instanceof ApiRequestError && isApiError(error.body) && error.status === 404) {
        // Ligne disparue entre-temps (supprimée ailleurs) : message du serveur.
        toast.error(codeText(error.body.code, error.body.params))
        if (key !== NEW) cancel(key)
      }
      return false
    } finally {
      saving.current.delete(key)
    }
  }

  function update(key: RowKey, field: string, value: string) {
    setDrafts((current) => ({ ...current, [key]: { ...draftOf(key), [field]: value } }))
    dropped.current.delete(key)
    if (savedKey === key) setSavedKey(null)
  }

  function handleKeyDown(key: RowKey, event: KeyboardEvent<HTMLElement>) {
    if (event.key === 'Escape') {
      event.preventDefault()
      cancel(key)
    } else if (event.key === 'Enter') {
      event.preventDefault()
      void save(key, true).then((ok) => {
        if (ok) openNewRow()
      })
    }
  }

  /** Focus sorti de la ligne : une ligne neuve jamais remplie disparaît, sinon on enregistre. */
  function handleRowBlur(key: RowKey, event: FocusEvent<HTMLTableRowElement>) {
    if (event.relatedTarget instanceof Node && event.currentTarget.contains(event.relatedTarget)) return
    // Menu « ⋯ » de la ligne (portail) : l'action abandonne la saisie, ou la prochaine vraie sortie l'enregistre.
    if (event.relatedTarget instanceof Element && event.relatedTarget.closest('[role="menu"]')) return
    if (key === NEW && neverFilled(draftOf(NEW))) {
      cancel(NEW)
      return
    }
    void save(key)
  }

  /** Supprimer (ou action du menu) : la saisie en cours de la ligne est abandonnée, sans enregistrement. */
  function handleDelete(key: RowKey, row: R, action: ((row: R) => void) | undefined = onDelete) {
    dropped.current.add(key)
    cancel(key)
    if (savedKey === key) setSavedKey(null)
    action?.(row)
  }

  function renderActions(key: RowKey, row: R) {
    if (rowMenu) {
      return (
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon" aria-label={rowMenu.label(row)}>
              <EllipsisIcon aria-hidden="true" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            {rowMenu.actions(row).map((action) => (
              <DropdownMenuItem key={action.label} onSelect={() => handleDelete(key, row, action.onSelect)}>
                {action.label}
              </DropdownMenuItem>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>
      )
    }
    if (!onDelete || !deleteLabel) return null
    return (
      <Button variant="ghost" size="icon" aria-label={deleteLabel(row)} onClick={() => handleDelete(key, row)}>
        <Trash2Icon aria-hidden="true" />
      </Button>
    )
  }

  function handleAdd() {
    if (newRow) requestFocus(NEW, firstField)
    else openNewRow()
  }

  function renderRow(key: RowKey, row: R | undefined) {
    const draft = draftOf(key)
    const error = errors[key]
    const label = row ? rowLabel(row) : t('app.editableTable.newRow')
    return (
      <TableRow key={key} onBlur={(event) => handleRowBlur(key, event)} data-row={key}>
        {columns.map((column) => {
          if (!isField(column)) {
            return (
              <TableCell key={column.key} className={column.className}>
                {column.render({ row, draft, dirty: isDirty(key) })}
              </TableCell>
            )
          }
          const invalid = error?.field === column.key
          const errorId = `${id}-${key}-${column.key}-error`
          const ref = `${key}:${column.key}`
          const register = (element: HTMLElement | null) => {
            if (element) inputs.current.set(ref, element)
            else inputs.current.delete(ref)
          }
          const cellLabel = t('app.editableTable.cellLabel', { column: column.label ?? column.header, row: label })
          const ToolbarCell = column.kind === 'levels' ? LevelsCell : DaysCell
          return (
            <TableCell key={column.key} className={column.className}>
              {column.kind === 'days' || column.kind === 'levels' ? (
                <ToolbarCell
                  value={draft[column.key]}
                  label={cellLabel}
                  invalid={invalid}
                  describedBy={invalid ? errorId : undefined}
                  onChange={(value) => update(key, column.key, value)}
                  onKeyDown={(event) => handleKeyDown(key, event)}
                  register={register}
                />
              ) : (
                <div className="flex items-center gap-1">
                  <Input
                    ref={register}
                    type={column.kind === 'time' ? 'time' : 'text'}
                    inputMode={column.kind === 'number' ? 'decimal' : undefined}
                    value={draft[column.key]}
                    onChange={(event) => update(key, column.key, event.target.value)}
                    onKeyDown={(event) => handleKeyDown(key, event)}
                    aria-label={cellLabel}
                    aria-invalid={invalid ? true : undefined}
                    aria-describedby={invalid ? errorId : undefined}
                    className={cn(
                      'h-8 border-transparent bg-transparent shadow-none hover:border-input focus-visible:bg-background',
                      column.kind === 'number' && 'w-20 text-right',
                      column.kind === 'time' && 'w-28',
                    )}
                  />
                  {column.suffix && (
                    <span aria-hidden="true" className="typo-label text-muted-foreground">
                      {column.suffix}
                    </span>
                  )}
                </div>
              )}
              {invalid && (
                <p id={errorId} role="alert" className="mt-1 typo-label whitespace-normal text-destructive">
                  {error.text}
                </p>
              )}
            </TableCell>
          )
        })}
        <TableCell className="w-32 typo-label text-status-ok">
          {/* Zone toujours présente : seul son texte change, pour être annoncé. */}
          <span role="status">{savedKey === key ? t('app.editableTable.saved') : ''}</span>
        </TableCell>
        <TableCell className="w-12 text-right">
          {row && renderActions(key, row)}
        </TableCell>
      </TableRow>
    )
  }

  if (ordered.length === 0 && !newRow) {
    return (
      <p className="text-muted-foreground">
        {emptyText}{' '}
        <Button variant="link" className="h-auto p-0" onClick={openNewRow}>
          {emptyAddLabel}
        </Button>
      </p>
    )
  }

  return (
    <div className="flex flex-col items-start gap-3">
      <Table>
        <caption className="sr-only">{caption}</caption>
        <TableHeader>
          <TableRow>
            {columns.map((column) => (
              <TableHead key={column.key}>{column.header}</TableHead>
            ))}
            <TableHead>
              <span className="sr-only">{t('app.editableTable.status')}</span>
            </TableHead>
            <TableHead>
              <span className="sr-only">{t('app.editableTable.actions')}</span>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {ordered.map((row) => renderRow(row.id, row))}
          {newRow && renderRow(NEW, undefined)}
        </TableBody>
      </Table>
      <Button variant="outline" onClick={handleAdd}>
        {addLabel}
      </Button>
    </div>
  )
}

/** Chargement : lignes `Skeleton` ; l'état est annoncé en texte. */
export function EditableTableSkeleton({ columns, label }: { columns: number; label: string }) {
  return (
    <div role="status" aria-live="polite">
      <span className="sr-only">{label}</span>
      <Table>
        <TableBody>
          {[0, 1, 2].map((row) => (
            <TableRow key={row}>
              {Array.from({ length: columns }, (_, column) => (
                <TableCell key={column}>
                  <Skeleton className="h-5 w-full" />
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}
