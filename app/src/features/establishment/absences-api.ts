import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiRequestError, api, isApiError } from '@/api/client'
import type { components } from '@/api/schema'
import { t } from '@/i18n'
import { type AbsencePeriod, formatAbsence, formatDuration } from '@/lib/format'
import { toastIfSaveFailed } from './establishment-api'
import { teachersQueryKey, toastRefusal } from './teachers-api'

export type Absence = components['schemas']['AbsenceResponse']
export type AbsenceInput = components['schemas']['AbsenceRequest']

/** Sous la clé des professeurs : invalider la liste des professeurs relit aussi les absences. */
export const absencesQueryKey = (id: number, teacherId: number) => [...teachersQueryKey(id), teacherId, 'absences'] as const

const teacherPath = (id: number, teacherId: number) => ({
  params: { path: { establishment_id: id, teacher_id: teacherId } },
})
const absencePath = (id: number, teacherId: number, absenceId: number) => ({
  params: { path: { establishment_id: id, teacher_id: teacherId, absence_id: absenceId } },
})

/** Dates et heures d'une absence enregistrée (corps d'une écriture ou d'un « Annuler »). */
export function inputOf({ start_date, start_minute, end_date, end_minute }: Absence): AbsenceInput {
  return { start_date, start_minute, end_date, end_minute }
}

/** Absences du professeur, dans l'ordre chronologique (tri du serveur). */
export function useAbsences(id: number, teacherId: number) {
  return useQuery({
    queryKey: absencesQueryKey(id, teacherId),
    queryFn: async () => {
      const { data, error, response } = await api.GET(
        '/api/establishments/{establishment_id}/teachers/{teacher_id}/absences',
        teacherPath(id, teacherId),
      )
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
  })
}

/**
 * Écritures sur les absences d'un professeur. Un refus (422, 409) est affiché par l'appelant,
 * un échec réseau ou 5xx garde le Toast commun. Après chaque écriture, les absences et la
 * liste des professeurs (résumé de la ligne : prochaine absence et nombre) sont relues.
 */
export function useAbsenceMutations(id: number, teacherId: number) {
  const queryClient = useQueryClient()
  const options = {
    meta: { ownErrorMessage: true },
    onError: toastIfSaveFailed,
    // La clé des professeurs couvre aussi celle des absences.
    onSettled: () => queryClient.invalidateQueries({ queryKey: teachersQueryKey(id) }),
  }

  const create = useMutation({
    ...options,
    mutationFn: async (body: AbsenceInput) => {
      const { data, error, response } = await api.POST(
        '/api/establishments/{establishment_id}/teachers/{teacher_id}/absences',
        { ...teacherPath(id, teacherId), body },
      )
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
  })

  const replace = useMutation({
    ...options,
    mutationFn: async ({ absenceId, body }: { absenceId: number; body: AbsenceInput }) => {
      const { data, error, response } = await api.PUT(
        '/api/establishments/{establishment_id}/teachers/{teacher_id}/absences/{absence_id}',
        { ...absencePath(id, teacherId, absenceId), body },
      )
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
  })

  const remove = useMutation({
    ...options,
    mutationFn: async (absenceId: number) => {
      const { error, response } = await api.DELETE(
        '/api/establishments/{establishment_id}/teachers/{teacher_id}/absences/{absence_id}',
        absencePath(id, teacherId, absenceId),
      )
      if (response.ok) return
      throw new ApiRequestError(response.status, error)
    },
  })

  /**
   * « Annuler » une suppression : l'absence exacte est recréée avec le même id. Le refus est
   * affiché ici (Toast du code), même si le `Sheet` a été fermé avant le clic.
   */
  const restore = useMutation({
    ...options,
    onError: (error: unknown) => {
      toastIfSaveFailed(error)
      toastRefusal(error)
    },
    mutationFn: async (absence: Absence) => {
      const { error, response } = await api.POST(
        '/api/establishments/{establishment_id}/teachers/{teacher_id}/absences/{absence_id}/restore',
        { ...absencePath(id, teacherId, absence.id), body: inputOf(absence) },
      )
      if (response.ok) return
      throw new ApiRequestError(response.status, error)
    },
  })

  return { create, replace, remove, restore }
}

/** Refus affiché par le formulaire : sous un champ (`field`), ou sous le formulaire (`''`). */
export type AbsenceFormError = { field: string; text: string }

/**
 * Refus du serveur pour une absence, rattaché au champ affiché : `ABSENCE_INVALIDE`
 * (`field`, `step_minutes` pour une heure hors du pas), `ABSENCE_CHEVAUCHEMENT` (sous le
 * formulaire, avec la puce de l'absence existante). Tout autre refus : `null`.
 */
export function absenceFormError(error: unknown): AbsenceFormError | null {
  if (!(error instanceof ApiRequestError) || !isApiError(error.body)) return null
  const { code, params } = error.body
  if (error.status === 409 && code === 'ABSENCE_CHEVAUCHEMENT') {
    const existing = params as unknown as AbsencePeriod
    return { field: '', text: t('app.pages.establishment.teachers.absences.overlap', { absence: formatAbsence(existing) }) }
  }
  if (error.status !== 422 || code !== 'ABSENCE_INVALIDE') return null
  const field = typeof params.field === 'string' ? params.field : ''
  const step = params.step_minutes
  const text =
    typeof step === 'number'
      ? t('app.pages.establishment.teachers.absences.errorStep', { step: formatDuration(step) })
      : field === 'end_date' || field === 'end_minute'
        ? t('app.pages.establishment.teachers.absences.errorOrder')
        : t('app.pages.establishment.teachers.absences.errorDate')
  return { field, text }
}
