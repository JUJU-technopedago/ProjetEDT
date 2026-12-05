import { Trash2Icon } from 'lucide-react'
import { useEffect, useId, useRef, useState, type FocusEvent, type KeyboardEvent } from 'react'
import { toast } from 'sonner'
import { ApiRequestError, isApiError } from '@/api/client'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { t } from '@/i18n'
import { codeText, refusal } from './establishment-api'

/** Valeurs saisies d'une ligne, par colonne (texte brut, jamais validé ici). */
export type Draft = Record<string, string>

/** Colonne éditable ; 2.2 n'a que des cellules texte, d'autres genres viendront avec 2.3–2.4. */
export type EditableColumn<D extends Draft> = {
  key: keyof D & string
  header: string
  kind: 'text'
  className?: string
}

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
  onCreate,
  onUpdate,
  onDelete,
  rowLabel,
  deleteLabel,
  caption,
  addLabel,
  emptyText,
  emptyAddLabel,
}: {
  rows: readonly R[]
  columns: readonly EditableColumn<D>[]
  toDraft: (row: R) => D
  emptyDraft: D
  /** Colonne visée par chaque code de refus ; sinon la première. */
  fieldOfCode?: Record<string, keyof D & string>
  /** Crée la ligne ; rejette avec `ApiRequestError` en cas d'échec. */
  onCreate: (draft: D) => Promise<R>
  onUpdate: (row: R, draft: D) => Promise<R>
  onDelete: (row: R) => void
  /** Nom de la ligne enregistrée (« Salle 3 »), pour les noms accessibles. */
  rowLabel: (row: R) => string
  deleteLabel: (row: R) => string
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
  const inputs = useRef(new Map<string, HTMLInputElement>())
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

  const firstField = columns[0].key
  const rowOf = (key: RowKey) => (typeof key === 'number' ? byId.get(key) : undefined)
  const savedDraft = (key: RowKey) => {
    const row = rowOf(key)
    return row ? toDraft(row) : emptyDraft
  }
  const draftOf = (key: RowKey) => drafts[key] ?? savedDraft(key)
  const sameDraft = (a: D, b: D) => columns.every((column) => a[column.key] === b[column.key])
  const isDirty = (key: RowKey) => drafts[key] !== undefined && !sameDraft(drafts[key], savedDraft(key))
  const neverFilled = (draft: D) => columns.every((column) => draft[column.key] === '')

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

  /** Reste saisi après `sent` : la suite du texte envoyé, ou toute la saisie si elle a changé. */
  function leftover(current: D, sent: D): D {
    const next = { ...current }
    for (const column of columns) {
      const value = current[column.key]
      const before = sent[column.key]
      next[column.key] = (value.startsWith(before) ? value.slice(before.length) : value) as D[keyof D & string]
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
        const field = fieldOfCode[failure.code] ?? firstField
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

  function handleKeyDown(key: RowKey, event: KeyboardEvent<HTMLInputElement>) {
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
    if (key === NEW && neverFilled(draftOf(NEW))) {
      cancel(NEW)
      return
    }
    void save(key)
  }

  /** Supprimer : la saisie en cours de la ligne est abandonnée, sans enregistrement. */
  function handleDelete(key: RowKey, row: R) {
    dropped.current.add(key)
    cancel(key)
    if (savedKey === key) setSavedKey(null)
    onDelete(row)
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
          const invalid = error?.field === column.key
          const errorId = `${id}-${key}-${column.key}-error`
          return (
            <TableCell key={column.key} className={column.className}>
              <Input
                ref={(element) => {
                  const ref = `${key}:${column.key}`
                  if (element) inputs.current.set(ref, element)
                  else inputs.current.delete(ref)
                }}
                value={draft[column.key]}
                onChange={(event) => update(key, column.key, event.target.value)}
                onKeyDown={(event) => handleKeyDown(key, event)}
                aria-label={t('app.editableTable.cellLabel', { column: column.header, row: label })}
                aria-invalid={invalid ? true : undefined}
                aria-describedby={invalid ? errorId : undefined}
                className="h-8 border-transparent bg-transparent shadow-none hover:border-input focus-visible:bg-background"
              />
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
          {row && (
            <Button variant="ghost" size="icon" aria-label={deleteLabel(row)} onClick={() => handleDelete(key, row)}>
              <Trash2Icon aria-hidden="true" />
            </Button>
          )}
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
