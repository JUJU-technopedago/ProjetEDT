import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { ApiRequestError, api, isApiError } from '@/api/client'
import type { components } from '@/api/schema'
import { establishmentsQueryKey } from '@/features/establishments/establishments'
import { codeText, tabsQueryKey, toastIfSaveFailed } from './establishment-api'

export type Teacher = components['schemas']['TeacherResponse']
export type TeacherInput = components['schemas']['TeacherRequest']
export type TeacherState = components['schemas']['TeacherState']
export type UnavailabilitySlot = components['schemas']['UnavailabilitySlotRequest']

/** Refus d'une écriture hors de la grille (archivage, « Annuler », indisponibilités) : Toast du code. */
export function toastRefusal(error: unknown) {
  if (error instanceof ApiRequestError && error.status < 500 && isApiError(error.body)) {
    toast.error(codeText(error.body.code, error.body.params))
  }
}

/** Professeurs actifs ; `[…, 'archived']` : liste archivés compris (même préfixe, relue avec). */
export const teachersQueryKey = (id: number) => [...establishmentsQueryKey, id, 'teachers'] as const
const withArchivedQueryKey = (id: number) => [...teachersQueryKey(id), 'archived'] as const

const path = (id: number) => ({ params: { path: { establishment_id: id } } })
const teacherPath = (id: number, teacherId: number) => ({
  params: { path: { establishment_id: id, teacher_id: teacherId } },
})

/** État complet d'un professeur enregistré (pour « Annuler »). */
export function stateOf(teacher: Teacher): TeacherState {
  const { first_name, last_name, allowed_levels, preferred_levels, planned_minutes, archived } = teacher
  return { first_name, last_name, allowed_levels, preferred_levels, planned_minutes, archived }
}

/** Professeurs actifs, en ordre alphabétique naturel par NOM puis prénom (tri du serveur). */
export function useTeachers(id: number) {
  return useQuery({
    queryKey: teachersQueryKey(id),
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/establishments/{establishment_id}/teachers', path(id))
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
  })
}

/** Professeurs archivés (lecture seule), demandés seulement quand `enabled`. */
export function useArchivedTeachers(id: number, enabled: boolean) {
  return useQuery({
    queryKey: withArchivedQueryKey(id),
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/establishments/{establishment_id}/teachers', {
        params: { path: { establishment_id: id }, query: { include_archived: true } },
      })
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    enabled,
    select: (teachers: Teacher[]) => teachers.filter((teacher) => teacher.archived),
  })
}

/**
 * Écritures sur les professeurs. Un refus (4xx) est affiché par l'appelant, un échec réseau
 * ou 5xx garde le Toast commun. Après chaque écriture, les listes et l'état des onglets
 * sont relus. Aucune ne supprime un professeur : il est archivé.
 */
export function useTeacherMutations(id: number) {
  const queryClient = useQueryClient()
  const key = teachersQueryKey(id)
  const options = {
    meta: { ownErrorMessage: true },
    onError: toastIfSaveFailed,
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: key }),
        queryClient.invalidateQueries({ queryKey: tabsQueryKey(id) }),
      ]),
  }
  // Réponse posée dans le cache des actifs tout de suite : pas d'ancienne valeur affichée.
  const setActive = (update: (teachers: Teacher[]) => Teacher[]) =>
    queryClient.setQueryData<Teacher[]>(key, (teachers) => (teachers ? update(teachers) : teachers))
  const put = (teacher: Teacher) =>
    setActive((teachers) => {
      const others = teachers.filter((t) => t.id !== teacher.id)
      if (teacher.archived) return others
      return teachers.some((t) => t.id === teacher.id)
        ? teachers.map((t) => (t.id === teacher.id ? teacher : t))
        : [...teachers, teacher]
    })

  const create = useMutation({
    ...options,
    mutationFn: async (body: TeacherInput) => {
      const { data, error, response } = await api.POST('/api/establishments/{establishment_id}/teachers', {
        ...path(id),
        body,
      })
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    onSuccess: put,
  })

  const replace = useMutation({
    ...options,
    mutationFn: async ({ teacherId, body }: { teacherId: number; body: TeacherInput }) => {
      const { data, error, response } = await api.PUT('/api/establishments/{establishment_id}/teachers/{teacher_id}', {
        ...teacherPath(id, teacherId),
        body,
      })
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    onSuccess: put,
  })

  /** Archive (`archived: true`) ou réactive un professeur. */
  const setArchived = useMutation({
    ...options,
    mutationFn: async ({ teacherId, archived }: { teacherId: number; archived: boolean }) => {
      const { data, error, response } = archived
        ? await api.POST(
            '/api/establishments/{establishment_id}/teachers/{teacher_id}/archive',
            teacherPath(id, teacherId),
          )
        : await api.POST(
            '/api/establishments/{establishment_id}/teachers/{teacher_id}/unarchive',
            teacherPath(id, teacherId),
          )
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    onSuccess: put,
  })

  /** Remplace toutes les indisponibilités récurrentes ; le professeur renvoyé est posé dans le cache. */
  const replaceUnavailability = useMutation({
    ...options,
    mutationFn: async ({ teacherId, slots }: { teacherId: number; slots: UnavailabilitySlot[] }) => {
      const { data, error, response } = await api.PUT(
        '/api/establishments/{establishment_id}/teachers/{teacher_id}/unavailability',
        { ...teacherPath(id, teacherId), body: { weekly_unavailability: slots } },
      )
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    onSuccess: put,
  })

  /** « Annuler » : rétablit `previous` (`null` : retire un professeur tout juste créé) si le professeur vaut `expected`. */
  const restore = useMutation({
    ...options,
    mutationFn: async ({
      teacherId,
      expected,
      previous,
    }: {
      teacherId: number
      expected: TeacherState
      previous: TeacherState | null
    }) => {
      const { error, response } = await api.POST(
        '/api/establishments/{establishment_id}/teachers/{teacher_id}/restore',
        { ...teacherPath(id, teacherId), body: { expected, previous } },
      )
      if (response.ok) return
      throw new ApiRequestError(response.status, error)
    },
    onSuccess: (_: void, { teacherId, previous }) => {
      if (previous === null || previous.archived) setActive((teachers) => teachers.filter((t) => t.id !== teacherId))
    },
  })

  return { create, replace, setArchived, restore, replaceUnavailability }
}
