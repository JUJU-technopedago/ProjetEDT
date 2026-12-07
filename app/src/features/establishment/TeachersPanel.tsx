import { EllipsisIcon } from 'lucide-react'
import { useId, useMemo, useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { toastUndo } from '@/components/toasts'
import { t } from '@/i18n'
import { formatAbsence, formatDuration } from '@/lib/format'
import { AbsencesSheet } from './AbsencesSheet'
import { EditableTable, EditableTableSkeleton, type EditableColumn } from './EditableTable'
import { hoursText, minutesOfHours } from './input'
import { LEVELS, levelLabel, levelsOf, levelsText, parseLevels } from './levels'
import {
  type Teacher,
  type TeacherInput,
  type TeacherState,
  stateOf,
  toastRefusal,
  useArchivedTeachers,
  useTeacherMutations,
  useTeachers,
} from './teachers-api'
import { UnavailabilitySheet } from './UnavailabilitySheet'
import { unavailabilitySummary } from './unavailability'

/** Saisie d'une ligne, en texte : niveaux « A1,A2,B1* » (`*` = préféré), volume en heures « 32 ». */
type TeacherDraft = {
  first_name: string
  last_name: string
  levels: string
  planned_minutes: string
}

const EMPTY: TeacherDraft = { first_name: '', last_name: '', levels: '', planned_minutes: '' }

// --- Conversions saisie ↔ API (aucune règle ici : le serveur juge chaque valeur) --------

function toDraft(teacher: Teacher): TeacherDraft {
  return {
    first_name: teacher.first_name,
    last_name: teacher.last_name,
    levels: levelsText(teacher.allowed_levels, teacher.preferred_levels),
    planned_minutes: hoursText(teacher.planned_minutes),
  }
}

const bodyOf = (draft: TeacherDraft): TeacherInput => ({
  first_name: draft.first_name,
  last_name: draft.last_name,
  ...levelsOf(draft.levels),
  // Volume saisi en heures, envoyé en minutes entières.
  planned_minutes: minutesOfHours(draft.planned_minutes),
})

/** Refus des niveaux (`allowed_levels`, `preferred_levels`) : sous la cellule Niveaux. */
const LEVEL_FIELDS: Record<string, keyof TeacherDraft> = { allowed_levels: 'levels', preferred_levels: 'levels' }

const sameState = (a: TeacherState, b: TeacherState) => JSON.stringify(a) === JSON.stringify(b)

/** Nom complet de la fiche, unique grâce à l'identifiant (homonymes permis). */
const rowLabel = (teacher: Teacher) => `${teacher.first_name} ${teacher.last_name} #${teacher.id}`

/** Niveaux en lecture seule (DESIGN.md « Badge de niveau ») : `Badge` outline, étoile pleine si préféré. */
function LevelsText({ teacher }: { teacher: Teacher }) {
  const states = parseLevels(levelsText(teacher.allowed_levels, teacher.preferred_levels))
  const shown = LEVELS.filter((level) => states[level] !== 'off')
  return (
    <span className="flex gap-1">
      <span className="sr-only">{shown.map((level) => levelLabel(level, states[level])).join(' ; ')}</span>
      {shown.map((level) => (
        <Badge key={level} variant="outline" aria-hidden="true" className="tabular-nums">
          {level}
          {states[level] === 'preferred' && '★'}
        </Badge>
      ))}
    </span>
  )
}

/** Résumé des indisponibilités récurrentes (« Toujours disponible », « Indisponible : mar. 9 h–12 h »). */
function UnavailabilitySummary({ teacher }: { teacher: Teacher }) {
  return <span className="tabular-nums">{unavailabilitySummary(teacher.weekly_unavailability)}</span>
}

/** Colonne « Indisponibilités » d'un professeur actif : résumé et bouton qui ouvre la grille. */
function UnavailabilityCell({ teacher, onOpen }: { teacher: Teacher; onOpen: (teacher: Teacher) => void }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <UnavailabilitySummary teacher={teacher} />
      <Button
        type="button"
        variant="outline"
        size="sm"
        aria-label={t('app.pages.establishment.teachers.unavailabilityButton', { name: rowLabel(teacher) })}
        onClick={() => onOpen(teacher)}
      >
        {t('app.pages.establishment.teachers.unavailability')}
      </Button>
    </div>
  )
}

/** Résumé des absences datées (UX-DR13) : la prochaine et leur nombre, ou « Aucune absence ». */
function absenceSummary(teacher: Teacher): string {
  if (teacher.absence_count === 0) return t('app.pages.establishment.teachers.absences.none')
  const next = teacher.next_absence
    ? formatAbsence(teacher.next_absence)
    : t('app.pages.establishment.teachers.absences.noneUpcoming')
  return t('app.pages.establishment.teachers.absences.summary', { next, count: teacher.absence_count })
}

/** Colonne « Absences » (story 2.7), archivés compris : résumé et bouton qui ouvre le `Sheet`. */
function AbsencesCell({ teacher, onOpen }: { teacher: Teacher; onOpen: (teacher: Teacher) => void }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="tabular-nums">{absenceSummary(teacher)}</span>
      <Button
        type="button"
        variant="outline"
        size="sm"
        aria-label={t('app.pages.establishment.teachers.absences.button', { name: rowLabel(teacher) })}
        onClick={() => onOpen(teacher)}
      >
        {t('app.pages.establishment.teachers.absences.column')}
      </Button>
    </div>
  )
}

/** Archivés, sous le tableau : lecture seule, mention « (archivé) », menu « Réactiver ». */
function ArchivedTable({
  teachers,
  onUnarchive,
  onOpenAbsences,
}: {
  teachers: Teacher[]
  onUnarchive: (teacher: Teacher) => void
  onOpenAbsences: (teacher: Teacher) => void
}) {
  if (teachers.length === 0) return <p className="text-muted-foreground">{t('app.pages.establishment.teachers.noArchived')}</p>
  return (
    <Table>
      <caption className="sr-only">{t('app.pages.establishment.teachers.archivedCaption')}</caption>
      <TableHeader>
        <TableRow>
          <TableHead>{t('app.pages.establishment.teachers.id')}</TableHead>
          <TableHead>{t('app.pages.establishment.teachers.firstName')}</TableHead>
          <TableHead>{t('app.pages.establishment.teachers.lastName')}</TableHead>
          <TableHead>{t('app.pages.establishment.teachers.levels')}</TableHead>
          <TableHead>{t('app.pages.establishment.teachers.planned')}</TableHead>
          <TableHead>{t('app.pages.establishment.teachers.unavailability')}</TableHead>
          <TableHead>{t('app.pages.establishment.teachers.absences.column')}</TableHead>
          <TableHead>
            <span className="sr-only">{t('app.editableTable.actions')}</span>
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {teachers.map((teacher) => (
          <TableRow key={teacher.id} className="text-muted-foreground">
            <TableCell className="tabular-nums">#{teacher.id}</TableCell>
            <TableCell>{teacher.first_name}</TableCell>
            <TableCell>
              {teacher.last_name} {t('app.pages.establishment.teachers.archivedMark')}
            </TableCell>
            <TableCell>
              <LevelsText teacher={teacher} />
            </TableCell>
            <TableCell className="tabular-nums">{formatDuration(teacher.planned_minutes)}</TableCell>
            <TableCell>
              <UnavailabilitySummary teacher={teacher} />
            </TableCell>
            <TableCell>
              <AbsencesCell teacher={teacher} onOpen={onOpenAbsences} />
            </TableCell>
            <TableCell className="w-12 text-right">
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="ghost" size="icon" aria-label={t('app.pages.establishment.teachers.menu', { name: rowLabel(teacher) })}>
                    <EllipsisIcon aria-hidden="true" />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem onSelect={() => onUnarchive(teacher)}>{t('app.pages.establishment.teachers.unarchive')}</DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

/**
 * Onglet Professeurs : tableau éditable (identifiant, prénom, NOM, niveaux, volume habituel
 * par mois). Un professeur est archivé par le menu de sa ligne, jamais supprimé ; création,
 * modification, archivage et réactivation offrent « Annuler » (10 s). Les Toasts nomment le
 * professeur par sa forme courte calculée par le serveur (`display_name`).
 *
 * Colonne « Indisponibilités » (story 2.5) : résumé et bouton qui ouvre la grille de la
 * semaine dans un `Sheet` ; les archivés n'en montrent que le résumé.
 *
 * Colonne « Absences » (story 2.7) : prochaine absence et nombre, bouton qui ouvre le `Sheet`
 * des absences datées, archivés compris (préparer un retour).
 */
export function TeachersPanel({ establishmentId }: { establishmentId: number }) {
  const checkboxId = useId()
  const teachers = useTeachers(establishmentId)
  const [showArchived, setShowArchived] = useState(false)
  const archived = useArchivedTeachers(establishmentId, showArchived)
  const { create, replace, setArchived, restore } = useTeacherMutations(establishmentId)
  // Professeur dont la grille est ouverte (relu dans la liste pour suivre le cache).
  const [editingId, setEditingId] = useState<number | null>(null)
  const editing = teachers.data?.find((teacher) => teacher.id === editingId)
  // Professeur dont les absences sont ouvertes, actif ou archivé.
  const [absencesId, setAbsencesId] = useState<number | null>(null)
  const absencesOf =
    teachers.data?.find((teacher) => teacher.id === absencesId) ??
    archived.data?.find((teacher) => teacher.id === absencesId)

  const columns = useMemo<readonly EditableColumn<TeacherDraft, Teacher>[]>(
    () => [
      {
        key: 'id',
        header: t('app.pages.establishment.teachers.id'),
        kind: 'display',
        className: 'w-16 tabular-nums text-muted-foreground',
        render: ({ row }) => (row ? `#${row.id}` : ''),
      },
      { key: 'first_name', header: t('app.pages.establishment.teachers.firstName'), kind: 'text', className: 'min-w-32' },
      { key: 'last_name', header: t('app.pages.establishment.teachers.lastName'), kind: 'text', className: 'min-w-32' },
      { key: 'levels', header: t('app.pages.establishment.teachers.levels'), kind: 'levels' },
      {
        key: 'planned_minutes',
        header: t('app.pages.establishment.teachers.planned'),
        label: t('app.pages.establishment.teachers.plannedLabel'),
        suffix: t('app.pages.establishment.teachers.hoursSuffix'),
        kind: 'number',
      },
      {
        key: 'unavailability',
        header: t('app.pages.establishment.teachers.unavailability'),
        kind: 'display',
        className: 'min-w-56',
        render: ({ row }) => (row ? <UnavailabilityCell teacher={row} onOpen={(teacher) => setEditingId(teacher.id)} /> : ''),
      },
      {
        key: 'absences',
        header: t('app.pages.establishment.teachers.absences.column'),
        kind: 'display',
        className: 'min-w-56',
        render: ({ row }) => (row ? <AbsencesCell teacher={row} onOpen={(teacher) => setAbsencesId(teacher.id)} /> : ''),
      },
    ],
    [],
  )

  function offerUndo(message: string, teacherId: number, expected: TeacherState, previous: TeacherState | null) {
    toastUndo({
      message,
      onUndo: () => restore.mutate({ teacherId, expected, previous }, { onError: toastRefusal }),
    })
  }

  async function handleCreate(draft: TeacherDraft) {
    const created = await create.mutateAsync(bodyOf(draft))
    offerUndo(t('app.pages.establishment.teachers.created', { name: created.display_name }), created.id, stateOf(created), null)
    return created
  }

  async function handleUpdate(previous: Teacher, draft: TeacherDraft) {
    const updated = await replace.mutateAsync({ teacherId: previous.id, body: bodyOf(draft) })
    if (!sameState(stateOf(updated), stateOf(previous))) {
      offerUndo(t('app.pages.establishment.teachers.updated', { name: updated.display_name }), updated.id, stateOf(updated), stateOf(previous))
    }
    return updated
  }

  function changeArchived(teacher: Teacher, archive: boolean) {
    setArchived.mutate(
      { teacherId: teacher.id, archived: archive },
      {
        onSuccess: (changed) =>
          offerUndo(
            archive
              ? t('app.pages.establishment.teachers.archived', { name: changed.display_name })
              : t('app.pages.establishment.teachers.unarchived', { name: changed.display_name }),
            changed.id,
            stateOf(changed),
            stateOf(teacher),
          ),
        onError: toastRefusal,
      },
    )
  }

  // Une relecture en échec garde le tableau affiché (données en cache).
  if (teachers.isError && !teachers.data) {
    return <p role="alert">{t('app.pages.establishment.teachers.unavailable')}</p>
  }
  if (!teachers.data) {
    return <EditableTableSkeleton columns={columns.length + 2} label={t('app.pages.establishment.teachers.loading')} />
  }

  return (
    <div className="flex flex-col gap-4">
      <EditableTable
        rows={teachers.data}
        columns={columns}
        toDraft={toDraft}
        emptyDraft={EMPTY}
        onCreate={handleCreate}
        onUpdate={handleUpdate}
        columnOfField={LEVEL_FIELDS}
        rowLabel={rowLabel}
        rowMenu={{
          label: (teacher) => t('app.pages.establishment.teachers.menu', { name: rowLabel(teacher) }),
          actions: () => [{ label: t('app.pages.establishment.teachers.archive'), onSelect: (teacher) => changeArchived(teacher, true) }],
        }}
        caption={t('app.pages.establishment.teachers.caption')}
        addLabel={t('app.pages.establishment.teachers.add')}
        emptyText={t('app.pages.establishment.teachers.emptyText')}
        emptyAddLabel={t('app.pages.establishment.teachers.emptyAdd')}
      />
      <div className="flex items-center gap-2">
        <input
          id={checkboxId}
          type="checkbox"
          className="size-4 accent-primary"
          checked={showArchived}
          onChange={(event) => setShowArchived(event.target.checked)}
        />
        <label htmlFor={checkboxId}>{t('app.pages.establishment.teachers.showArchived')}</label>
      </div>
      {showArchived &&
        (archived.data ? (
          <ArchivedTable
            teachers={archived.data}
            onUnarchive={(teacher) => changeArchived(teacher, false)}
            onOpenAbsences={(teacher) => setAbsencesId(teacher.id)}
          />
        ) : archived.isError ? (
          <p role="alert">{t('app.pages.establishment.teachers.unavailable')}</p>
        ) : (
          <p role="status">{t('app.pages.establishment.teachers.loading')}</p>
        ))}
      {editing && (
        <UnavailabilitySheet
          key={editing.id}
          establishmentId={establishmentId}
          teacher={editing}
          onClose={() => setEditingId(null)}
        />
      )}
      {absencesOf && (
        <AbsencesSheet
          key={absencesOf.id}
          establishmentId={establishmentId}
          teacher={absencesOf}
          onClose={() => setAbsencesId(null)}
        />
      )}
    </div>
  )
}
