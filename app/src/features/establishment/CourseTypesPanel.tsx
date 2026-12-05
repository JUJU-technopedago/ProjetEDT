import { TriangleAlertIcon } from 'lucide-react'
import { useMemo, useState } from 'react'
import { toast } from 'sonner'
import { ApiRequestError, isApiError } from '@/api/client'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { toastUndo } from '@/components/toasts'
import { t } from '@/i18n'
import { LOCALE } from '@/lib/format'
import { cn } from '@/lib/utils'
import {
  type Coherence,
  type CourseType,
  type CourseTypeInput,
  type CourseTypeState,
  stateOf,
  useCourseTypeMutations,
  useCourseTypes,
  useDraftCoherence,
} from './course-types-api'
import { EditableTable, EditableTableSkeleton, type EditableColumn } from './EditableTable'
import { codeText } from './establishment-api'

/** Saisie d'une ligne, en texte : jours « 1,2,5 », heures « 09:00 », volume en heures « 60 ». */
type CourseTypeDraft = {
  name: string
  weekdays: string
  start_minute: string
  end_minute: string
  session_weeks: string
  planned_minutes: string
}

const EMPTY: CourseTypeDraft = {
  name: '',
  weekdays: '',
  start_minute: '',
  end_minute: '',
  session_weeks: '',
  planned_minutes: '',
}

// --- Conversions saisie ↔ API (aucune règle ici : le serveur juge chaque valeur) --------

const pad = (value: number) => String(value).padStart(2, '0')
const timeText = (minutes: number) => `${pad(Math.floor(minutes / 60))}:${pad(minutes % 60)}`
const hoursFormat = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 2, useGrouping: false })

/** « 09:30 » → 570 ; autre saisie → `null`. */
function minutesOfTime(text: string): number | null {
  const match = /^(\d{1,2}):(\d{2})$/.exec(text.trim())
  return match ? Number(match[1]) * 60 + Number(match[2]) : null
}

/** Nombre saisi (« 60 », « 16,5 », « 16.5 ») ; toute autre saisie → `null`. */
export function numberOf(text: string): number | null {
  const cleaned = text.trim()
  return /^\d+([.,]\d+)?$/.test(cleaned) ? Number(cleaned.replace(',', '.')) : null
}

function toDraft(courseType: CourseType): CourseTypeDraft {
  return {
    name: courseType.name,
    weekdays: courseType.weekdays.join(','),
    start_minute: timeText(courseType.start_minute),
    end_minute: timeText(courseType.end_minute),
    session_weeks: String(courseType.session_weeks),
    planned_minutes: hoursFormat.format(courseType.planned_minutes / 60),
  }
}

// L'API accepte `weekdays: null` (refusé avec `field`) ; la SPA envoie toujours une liste.
type Schedule = Omit<CourseTypeInput, 'name' | 'weekdays'> & { weekdays: number[] }

function scheduleOf(draft: CourseTypeDraft): Schedule {
  const hours = numberOf(draft.planned_minutes)
  return {
    weekdays: draft.weekdays.split(',').filter(Boolean).map(Number),
    start_minute: minutesOfTime(draft.start_minute),
    end_minute: minutesOfTime(draft.end_minute),
    session_weeks: numberOf(draft.session_weeks),
    // Volume saisi en heures, envoyé en minutes entières.
    planned_minutes: hours === null ? null : Math.round(hours * 60),
  }
}

const bodyOf = (draft: CourseTypeDraft): CourseTypeInput => ({ name: draft.name, ...scheduleOf(draft) })

/** Ligne sans aucune valeur : rien à demander au serveur. */
const isBlank = (schedule: Schedule) =>
  schedule.weekdays.length === 0 &&
  [schedule.start_minute, schedule.end_minute, schedule.session_weeks, schedule.planned_minutes].every(
    (value) => value === null,
  )

const sameState = (a: CourseTypeState, b: CourseTypeState) => JSON.stringify(a) === JSON.stringify(b)

// --- Colonne Cohérence ------------------------------------------------------------------

/**
 * Texte de la cohérence. `stale` : résultat d'un brouillon précédent, gardé en attendant le
 * nouveau, grisé et marqué `aria-busy` pour ne jamais passer pour le résultat courant.
 */
function CoherenceText({ coherence, stale }: { coherence: Coherence | null | undefined; stale: boolean }) {
  const ok = coherence?.code === 'COHERENCE_OK'
  return (
    <span
      aria-busy={stale ? true : undefined}
      className={cn(
        'inline-flex items-center gap-1 typo-label',
        stale ? 'text-muted-foreground' : ok ? 'text-status-ok' : 'text-status-warning',
      )}
    >
      {coherence && !ok && <TriangleAlertIcon aria-hidden="true" className="size-4 shrink-0" />}
      {coherence && codeText(coherence.code, coherence.params)}
    </span>
  )
}

/**
 * Cohérence d'une ligne : celle du serveur pour une ligne enregistrée, recalculée par le
 * serveur pendant la saisie (après un court délai, sans enregistrer).
 */
function CoherenceCell({
  establishmentId,
  row,
  draft,
  dirty,
}: {
  establishmentId: number
  row: CourseType | undefined
  draft: CourseTypeDraft
  dirty: boolean
}) {
  const editing = !row || dirty
  const schedule = scheduleOf(draft)
  const live = useDraftCoherence(establishmentId, editing && !isBlank(schedule) ? schedule : null)
  if (!editing) return <CoherenceText coherence={row.coherence} stale={false} />
  // Aucun résultat reçu encore pendant la saisie : celui de la ligne enregistrée, périmé.
  if (live.coherence === undefined) return <CoherenceText coherence={row?.coherence} stale={live.pending} />
  return <CoherenceText coherence={live.coherence} stale={live.pending} />
}

/** Refus d'une écriture hors de la grille (suppression, « Annuler ») : Toast du code. */
function toastRefusal(error: unknown) {
  if (error instanceof ApiRequestError && error.status < 500 && isApiError(error.body)) {
    toast.error(codeText(error.body.code, error.body.params))
  }
}

/**
 * Onglet Types de cours : tableau éditable (nom, jours, horaires fixes, durée de session,
 * volume par groupe) avec la cohérence volume/horaires calculée par le serveur. Chaque
 * création, modification ou suppression réussie offre « Annuler » (10 s).
 */
export function CourseTypesPanel({ establishmentId }: { establishmentId: number }) {
  const courseTypes = useCourseTypes(establishmentId)
  const { create, replace, remove, restore } = useCourseTypeMutations(establishmentId)
  // Le type reste connu pendant la fermeture animée du dialogue (titre inchangé).
  const [toDelete, setToDelete] = useState<CourseType | null>(null)
  const [confirming, setConfirming] = useState(false)

  const columns = useMemo<readonly EditableColumn<CourseTypeDraft, CourseType>[]>(
    () => [
      { key: 'name', header: t('app.pages.establishment.courseTypes.name'), kind: 'text', className: 'min-w-40' },
      { key: 'weekdays', header: t('app.pages.establishment.courseTypes.weekdays'), kind: 'days' },
      { key: 'start_minute', header: t('app.pages.establishment.courseTypes.start'), kind: 'time' },
      { key: 'end_minute', header: t('app.pages.establishment.courseTypes.end'), kind: 'time' },
      {
        key: 'session_weeks',
        header: t('app.pages.establishment.courseTypes.sessionWeeks'),
        label: t('app.pages.establishment.courseTypes.sessionWeeksLabel'),
        suffix: t('app.pages.establishment.courseTypes.weeksSuffix'),
        kind: 'number',
      },
      {
        key: 'planned_minutes',
        header: t('app.pages.establishment.courseTypes.planned'),
        label: t('app.pages.establishment.courseTypes.plannedLabel'),
        suffix: t('app.pages.establishment.courseTypes.hoursSuffix'),
        kind: 'number',
      },
      {
        key: 'coherence',
        header: t('app.pages.establishment.courseTypes.coherence'),
        kind: 'display',
        className: 'min-w-48',
        render: ({ row, draft, dirty }) => (
          <CoherenceCell establishmentId={establishmentId} row={row} draft={draft} dirty={dirty} />
        ),
      },
    ],
    [establishmentId],
  )

  function offerUndo(
    message: string,
    courseTypeId: number,
    expected: CourseTypeState | null,
    previous: CourseTypeState | null,
  ) {
    toastUndo({
      message,
      onUndo: () => restore.mutate({ courseTypeId, expected, previous }, { onError: toastRefusal }),
    })
  }

  async function handleCreate(draft: CourseTypeDraft) {
    const created = await create.mutateAsync(bodyOf(draft))
    offerUndo(
      t('app.pages.establishment.courseTypes.created', { name: created.name }),
      created.id,
      stateOf(created),
      null,
    )
    return created
  }

  async function handleUpdate(previous: CourseType, draft: CourseTypeDraft) {
    const updated = await replace.mutateAsync({ courseTypeId: previous.id, body: bodyOf(draft) })
    if (!sameState(stateOf(updated), stateOf(previous))) {
      offerUndo(
        t('app.pages.establishment.courseTypes.updated', { name: updated.name }),
        updated.id,
        stateOf(updated),
        stateOf(previous),
      )
    }
    return updated
  }

  function askDelete(courseType: CourseType) {
    setToDelete(courseType)
    setConfirming(true)
  }

  function confirmDelete() {
    const courseType = toDelete
    setConfirming(false)
    if (!courseType) return
    remove.mutate(courseType.id, {
      onSuccess: () =>
        offerUndo(
          t('app.pages.establishment.courseTypes.deleted', { name: courseType.name }),
          courseType.id,
          null,
          stateOf(courseType),
        ),
      onError: toastRefusal,
    })
  }

  // Une relecture en échec garde le tableau affiché (données en cache).
  if (courseTypes.isError && !courseTypes.data) {
    return <p role="alert">{t('app.pages.establishment.courseTypes.unavailable')}</p>
  }
  if (!courseTypes.data) {
    return (
      <EditableTableSkeleton
        columns={columns.length + 2}
        label={t('app.pages.establishment.courseTypes.loading')}
      />
    )
  }

  return (
    <>
      <EditableTable
        rows={courseTypes.data}
        columns={columns}
        toDraft={toDraft}
        emptyDraft={EMPTY}
        onCreate={handleCreate}
        onUpdate={handleUpdate}
        onDelete={askDelete}
        rowLabel={(courseType) => courseType.name}
        deleteLabel={(courseType) => t('app.pages.establishment.courseTypes.delete', { name: courseType.name })}
        caption={t('app.pages.establishment.courseTypes.caption')}
        addLabel={t('app.pages.establishment.courseTypes.add')}
        emptyText={t('app.pages.establishment.courseTypes.emptyText')}
        emptyAddLabel={t('app.pages.establishment.courseTypes.emptyAdd')}
      />
      <AlertDialog open={confirming} onOpenChange={setConfirming}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {t('app.pages.establishment.courseTypes.confirmTitle', { name: toDelete?.name ?? '' })}
            </AlertDialogTitle>
            <AlertDialogDescription>{t('app.pages.establishment.courseTypes.confirmBody')}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{t('app.pages.establishment.courseTypes.confirmCancel')}</AlertDialogCancel>
            <AlertDialogAction variant="destructive" onClick={confirmDelete}>
              {t('app.pages.establishment.courseTypes.confirmAction')}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}
