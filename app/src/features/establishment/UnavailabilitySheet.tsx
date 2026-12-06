import { useMemo, useRef, useState } from 'react'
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
import { Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { t } from '@/i18n'
import { useCourseTypes } from './course-types-api'
import { type Teacher, toastRefusal, useTeacherMutations } from './teachers-api'
import { UnavailabilityGrid } from './UnavailabilityGrid'
import { type Grid, copyMonday, emptyGrid, gridOf, hatchedGrid, sameGrid, slotsOf } from './unavailability'

/** Légende : chaque aspect est nommé, la couleur ne porte jamais seule l'information. */
function Legend() {
  const swatch = 'inline-block size-3 rounded-sm border border-unavailability-cell-border'
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 typo-label text-muted-foreground">
      <li className="flex items-center gap-1.5">
        <span aria-hidden="true" className={`${swatch} bg-unavailability-cell`} />
        {t('app.pages.establishment.unavailability.legendOn')}
      </li>
      <li className="flex items-center gap-1.5">
        <span aria-hidden="true" className={`${swatch} bg-background`} />
        {t('app.pages.establishment.unavailability.legendOff')}
      </li>
      <li className="flex items-center gap-1.5">
        <span
          aria-hidden="true"
          className={swatch}
          style={{
            backgroundImage:
              'repeating-linear-gradient(135deg, var(--unavailability-cell-border) 0 1px, transparent 1px 4px)',
          }}
        />
        {t('app.pages.establishment.unavailability.legendHatched')}
      </li>
    </ul>
  )
}

/**
 * `Sheet` « Indisponibilités de {display_name} » : grille de la semaine, enregistrée
 * explicitement (toutes les plages du professeur remplacées d'un coup, sans « Annuler »).
 * « Copier le lundi » et « Tout effacer » n'agissent que sur la saisie. Fermer avec des
 * modifications non enregistrées demande confirmation (`AlertDialog`).
 */
export function UnavailabilitySheet({
  establishmentId,
  teacher,
  onClose,
}: {
  establishmentId: number
  teacher: Teacher
  onClose: () => void
}) {
  const saved = useMemo(() => gridOf(teacher.weekly_unavailability), [teacher.weekly_unavailability])
  const [grid, setGrid] = useState<Grid>(saved)
  const [confirming, setConfirming] = useState(false)
  const gesture = useRef(false)
  const courseTypes = useCourseTypes(establishmentId)
  const hatched = useMemo(() => hatchedGrid(courseTypes.data ?? []), [courseTypes.data])
  const { replaceUnavailability } = useTeacherMutations(establishmentId)
  const dirty = !sameGrid(grid, saved)

  function requestClose() {
    if (dirty) setConfirming(true)
    else onClose()
  }

  function save() {
    replaceUnavailability.mutate(
      { teacherId: teacher.id, slots: slotsOf(grid) },
      {
        onSuccess: (updated) => {
          toast(t('app.pages.establishment.unavailability.saved', { name: updated.display_name }))
          onClose()
        },
        onError: toastRefusal,
      },
    )
  }

  return (
    <Sheet
      open
      onOpenChange={(open) => {
        if (!open) requestClose()
      }}
    >
      <SheetContent
        // Pendant un geste dans la grille, `Échap` l'abandonne sans fermer le panneau.
        onEscapeKeyDown={(event) => {
          if (gesture.current) event.preventDefault()
        }}
      >
        <SheetHeader className="pr-10">
          <SheetTitle>{t('app.pages.establishment.unavailability.title', { name: teacher.display_name })}</SheetTitle>
          <SheetDescription>{t('app.pages.establishment.unavailability.description')}</SheetDescription>
        </SheetHeader>
        <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-4">
          <Legend />
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="outline" size="sm" onClick={() => setGrid(copyMonday(grid))}>
              {t('app.pages.establishment.unavailability.copyMonday')}
            </Button>
            <Button type="button" variant="outline" size="sm" onClick={() => setGrid(emptyGrid())}>
              {t('app.pages.establishment.unavailability.clear')}
            </Button>
          </div>
          <UnavailabilityGrid
            value={grid}
            onChange={setGrid}
            hatched={hatched}
            label={t('app.pages.establishment.unavailability.gridLabel')}
            onGestureChange={(active) => {
              gesture.current = active
            }}
          />
        </div>
        <SheetFooter className="flex-row justify-end border-t">
          <Button type="button" variant="primary" onClick={save} disabled={!dirty || replaceUnavailability.isPending}>
            {t('app.pages.establishment.unavailability.save')}
          </Button>
        </SheetFooter>
        <AlertDialog open={confirming} onOpenChange={setConfirming}>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>{t('app.pages.establishment.unavailability.confirmTitle')}</AlertDialogTitle>
              <AlertDialogDescription>{t('app.pages.establishment.unavailability.confirmBody')}</AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>{t('app.pages.establishment.unavailability.confirmKeep')}</AlertDialogCancel>
              <AlertDialogAction variant="destructive" onClick={onClose}>
                {t('app.pages.establishment.unavailability.confirmDiscard')}
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </SheetContent>
    </Sheet>
  )
}
