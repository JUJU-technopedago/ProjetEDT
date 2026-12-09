import { useState } from 'react'
import { toast } from 'sonner'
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
import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { toastUndo } from '@/components/toasts'
import { t } from '@/i18n'
import { type AbsencePeriod, formatAbsence, todayIso } from '@/lib/format'
import { AbsenceForm } from './AbsenceForm'
import { type Absence, type AbsenceFormError, absenceFormError, useAbsenceMutations, useAbsences } from './absences-api'
import { useSettings } from './establishment-api'
import { type Teacher, toastRefusal } from './teachers-api'

/** Une absence est passée quand son dernier jour est avant aujourd'hui. */
const isPast = (absence: Absence, today: string) => absence.end_date < today

/** Formulaire ouvert : ajout (`'new'`) ou modification d'une absence (son id). */
type Editing = 'new' | number | null

function AbsenceChips({ absences, onOpen }: { absences: Absence[]; onOpen: (absence: Absence) => void }) {
  return (
    <ul className="flex flex-wrap gap-2">
      {absences.map((absence) => (
        <li key={absence.id}>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="tabular-nums"
            aria-label={t('app.pages.establishment.teachers.absences.chipLabel', { absence: formatAbsence(absence) })}
            onClick={() => onOpen(absence)}
          >
            {formatAbsence(absence)}
          </Button>
        </li>
      ))}
    </ul>
  )
}

/**
 * `Sheet` « Absences de {display_name} » (story 2.7) : absences à venir d'abord, dans l'ordre
 * chronologique, puis les passées repliées. « + Absence » ouvre le formulaire ; un clic sur
 * une puce permet de la modifier ou de la supprimer (`AlertDialog`, puis Toast « Annuler »
 * qui recrée l'absence exacte). Aucun motif. Ouvert aussi pour un professeur archivé. Les
 * heures suivent le pas de saisie des réglages de l'établissement (story 2.9), les dates son
 * format de saisie (story 2.11).
 */
export function AbsencesSheet({
  establishmentId,
  teacher,
  onClose,
}: {
  establishmentId: number
  teacher: Teacher
  onClose: () => void
}) {
  const settings = useSettings(establishmentId)
  const step = settings.data?.time_step_minutes
  const dateFormat = settings.data?.date_input_format
  const absences = useAbsences(establishmentId, teacher.id)
  const { create, replace, remove, restore } = useAbsenceMutations(establishmentId, teacher.id)
  const [editing, setEditing] = useState<Editing>(null)
  const [error, setError] = useState<AbsenceFormError | null>(null)
  const [toDelete, setToDelete] = useState<Absence | null>(null)
  const name = teacher.display_name

  const today = todayIso()
  const list = absences.data ?? []
  const upcoming = list.filter((absence) => !isPast(absence, today))
  const past = list.filter((absence) => isPast(absence, today))
  const current = typeof editing === 'number' ? list.find((absence) => absence.id === editing) : undefined

  function open(next: Editing) {
    setError(null)
    setEditing(next)
  }

  function refused(failure: unknown) {
    const shown = absenceFormError(failure)
    if (shown) setError(shown)
    else toastRefusal(failure)
  }

  function save(body: AbsencePeriod) {
    setError(null)
    if (editing === 'new') {
      create.mutate(body, {
        onSuccess: (created) => {
          toast(t('app.pages.establishment.teachers.absences.added', { name, absence: formatAbsence(created) }))
          setEditing(null)
        },
        onError: refused,
      })
    } else if (current) {
      replace.mutate(
        { absenceId: current.id, body },
        {
          onSuccess: (updated) => {
            toast(t('app.pages.establishment.teachers.absences.updated', { name, absence: formatAbsence(updated) }))
            setEditing(null)
          },
          onError: refused,
        },
      )
    }
  }

  function confirmDelete() {
    const absence = toDelete
    setToDelete(null)
    if (!absence) return
    remove.mutate(absence.id, {
      onSuccess: () => {
        setEditing(null)
        toastUndo({
          message: t('app.pages.establishment.teachers.absences.deleted', { name, absence: formatAbsence(absence) }),
          onUndo: () => restore.mutate(absence),
        })
      },
      onError: toastRefusal,
    })
  }

  const form =
    step === undefined || dateFormat === undefined || editing === null ? null : editing === 'new' ? (
      <AbsenceForm
        key="new"
        step={step}
        dateFormat={dateFormat}
        title={t('app.pages.establishment.teachers.absences.addTitle')}
        submitLabel={t('app.pages.establishment.teachers.absences.submit')}
        pending={create.isPending}
        error={error}
        onSubmit={save}
        onCancel={() => open(null)}
      />
    ) : current ? (
      <AbsenceForm
        key={current.id}
        step={step}
        dateFormat={dateFormat}
        initial={current}
        title={t('app.pages.establishment.teachers.absences.editTitle')}
        submitLabel={t('app.pages.establishment.teachers.absences.save')}
        pending={replace.isPending}
        error={error}
        onSubmit={save}
        onCancel={() => open(null)}
        extraActions={
          <Button type="button" variant="destructive" onClick={() => setToDelete(current)} disabled={remove.isPending}>
            {t('app.pages.establishment.teachers.absences.delete')}
          </Button>
        }
      />
    ) : null

  const loading = step === undefined || !absences.data
  const failed = settings.isError || absences.isError

  return (
    <Sheet
      open
      onOpenChange={(isOpen) => {
        if (!isOpen) onClose()
      }}
    >
      <SheetContent
        // Un clic sur le Toast « Annuler » ne ferme pas le panneau.
        onInteractOutside={(event) => {
          if (event.target instanceof Element && event.target.closest('[data-sonner-toaster]')) event.preventDefault()
        }}
      >
        <SheetHeader className="pr-10">
          <SheetTitle>{t('app.pages.establishment.teachers.absences.title', { name })}</SheetTitle>
          <SheetDescription>{t('app.pages.establishment.teachers.absences.description')}</SheetDescription>
        </SheetHeader>
        <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto px-4 pb-4">
          {loading ? (
            failed ? (
              <p role="alert">{t('app.pages.establishment.teachers.absences.unavailable')}</p>
            ) : (
              <p role="status">{t('app.pages.establishment.teachers.absences.loading')}</p>
            )
          ) : (
            <>
              {editing === null && (
                <Button type="button" variant="primary" className="self-start" onClick={() => open('new')}>
                  {t('app.pages.establishment.teachers.absences.add')}
                </Button>
              )}
              {form}
              <section className="flex flex-col gap-2" aria-labelledby={`absences-upcoming-${teacher.id}`}>
                <h3 id={`absences-upcoming-${teacher.id}`} className="typo-label text-muted-foreground">
                  {t('app.pages.establishment.teachers.absences.upcoming')}
                </h3>
                {upcoming.length === 0 ? (
                  <p className="text-muted-foreground">{t('app.pages.establishment.teachers.absences.emptyUpcoming')}</p>
                ) : (
                  <AbsenceChips absences={upcoming} onOpen={(absence) => open(absence.id)} />
                )}
              </section>
              {past.length > 0 && (
                <details className="flex flex-col gap-2">
                  <summary className="cursor-pointer typo-label text-muted-foreground">
                    {t('app.pages.establishment.teachers.absences.past', { count: past.length })}
                  </summary>
                  <div className="pt-2">
                    <AbsenceChips absences={past} onOpen={(absence) => open(absence.id)} />
                  </div>
                </details>
              )}
            </>
          )}
        </div>
        <AlertDialog
          open={toDelete !== null}
          onOpenChange={(isOpen) => {
            if (!isOpen) setToDelete(null)
          }}
        >
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>
                {t('app.pages.establishment.teachers.absences.confirmTitle', {
                  absence: toDelete ? formatAbsence(toDelete) : '',
                })}
              </AlertDialogTitle>
              <AlertDialogDescription>{t('app.pages.establishment.teachers.absences.confirmBody')}</AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>{t('app.pages.establishment.teachers.absences.confirmKeep')}</AlertDialogCancel>
              <AlertDialogAction variant="destructive" onClick={confirmDelete}>
                {t('app.pages.establishment.teachers.absences.confirmDelete')}
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </SheetContent>
    </Sheet>
  )
}
