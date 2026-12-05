import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { ApiRequestError, api } from '@/api/client'
import type { components } from '@/api/schema'
import { establishmentsQueryKey } from '@/features/establishments/establishments'
import { tabsQueryKey, toastIfSaveFailed } from './establishment-api'

export type CourseType = components['schemas']['CourseTypeResponse']
export type CourseTypeInput = components['schemas']['CourseTypeRequest']
export type CourseTypeState = components['schemas']['CourseTypeState']
export type CourseTypeDraftBody = components['schemas']['CourseTypeDraft']
export type Coherence = components['schemas']['CoherenceResponse']

export const courseTypesQueryKey = (id: number) => [...establishmentsQueryKey, id, 'course-types'] as const

/** Délai après la dernière modification d'une ligne avant de demander sa cohérence. */
export const COHERENCE_DELAY_MS = 300

const path = (id: number) => ({ params: { path: { establishment_id: id } } })
const typePath = (id: number, courseTypeId: number) => ({
  params: { path: { establishment_id: id, course_type_id: courseTypeId } },
})

/** État complet d'un type de cours enregistré (pour « Annuler »). */
export function stateOf(courseType: CourseType): CourseTypeState {
  const { name, weekdays, start_minute, end_minute, session_weeks, planned_minutes } = courseType
  return { name, weekdays, start_minute, end_minute, session_weeks, planned_minutes }
}

/** Types de cours de l'établissement, en ordre alphabétique naturel (tri du serveur). */
export function useCourseTypes(id: number) {
  return useQuery({
    queryKey: courseTypesQueryKey(id),
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/establishments/{establishment_id}/course-types', path(id))
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
  })
}

function useDebounced<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(timer)
  }, [value, delay])
  return debounced
}

/**
 * Cohérence volume/horaires d'une ligne en cours de saisie, calculée par le serveur après
 * un court délai, sans rien enregistrer. `coherence` : dernier résultat reçu (`null` si le
 * brouillon était incomplet, `undefined` si aucun) ; `pending` : ce résultat n'est pas
 * encore celui du brouillon courant. `body` nul : aucune demande, rien à afficher.
 */
export function useDraftCoherence(
  id: number,
  body: CourseTypeDraftBody | null,
): { coherence: Coherence | null | undefined; pending: boolean } {
  const key = body === null ? null : JSON.stringify(body)
  const debounced = useDebounced(key, COHERENCE_DELAY_MS)
  const query = useQuery({
    queryKey: [...courseTypesQueryKey(id), 'coherence', debounced],
    queryFn: async () => {
      const { data, error, response } = await api.POST('/api/establishments/{establishment_id}/course-types/coherence', {
        ...path(id),
        body: JSON.parse(debounced as string) as CourseTypeDraftBody,
      })
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    enabled: debounced !== null,
    // Le résultat précédent reste affiché (marqué « en attente ») pendant la demande suivante.
    placeholderData: keepPreviousData,
    staleTime: Infinity,
    retry: false,
  })
  if (key === null) return { coherence: undefined, pending: false }
  const pending = debounced !== key || query.isPlaceholderData || query.isFetching
  return { coherence: query.data?.coherence, pending }
}

/**
 * Écritures sur les types de cours. Chacune part tout de suite ; un refus (4xx) est affiché
 * par l'appelant, un échec réseau ou 5xx garde le Toast commun. Après chaque écriture, la
 * liste et l'état des onglets sont relus.
 */
export function useCourseTypeMutations(id: number) {
  const queryClient = useQueryClient()
  const key = courseTypesQueryKey(id)
  const options = {
    meta: { ownErrorMessage: true },
    onError: toastIfSaveFailed,
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: key, exact: true }),
        queryClient.invalidateQueries({ queryKey: tabsQueryKey(id) }),
      ]),
  }
  // La réponse est posée dans le cache tout de suite : pas d'ancienne valeur affichée en
  // attendant la relecture.
  const setTypes = (update: (types: CourseType[]) => CourseType[]) =>
    queryClient.setQueryData<CourseType[]>(key, (types) => (types ? update(types) : types))

  const create = useMutation({
    ...options,
    mutationFn: async (body: CourseTypeInput) => {
      const { data, error, response } = await api.POST('/api/establishments/{establishment_id}/course-types', {
        ...path(id),
        body,
      })
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    onSuccess: (courseType: CourseType) => setTypes((types) => [...types, courseType]),
  })

  const replace = useMutation({
    ...options,
    mutationFn: async ({ courseTypeId, body }: { courseTypeId: number; body: CourseTypeInput }) => {
      const { data, error, response } = await api.PUT(
        '/api/establishments/{establishment_id}/course-types/{course_type_id}',
        { ...typePath(id, courseTypeId), body },
      )
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    onSuccess: (courseType: CourseType) =>
      setTypes((types) => types.map((c) => (c.id === courseType.id ? courseType : c))),
  })

  const remove = useMutation({
    ...options,
    mutationFn: async (courseTypeId: number) => {
      const { error, response } = await api.DELETE(
        '/api/establishments/{establishment_id}/course-types/{course_type_id}',
        typePath(id, courseTypeId),
      )
      if (response.ok) return courseTypeId
      throw new ApiRequestError(response.status, error)
    },
    onSuccess: (courseTypeId: number) => setTypes((types) => types.filter((c) => c.id !== courseTypeId)),
  })

  /** « Annuler » : rétablit `previous` si le type est toujours exactement dans l'état `expected`. */
  const restore = useMutation({
    ...options,
    mutationFn: async ({
      courseTypeId,
      expected,
      previous,
    }: {
      courseTypeId: number
      expected: CourseTypeState | null
      previous: CourseTypeState | null
    }) => {
      const { error, response } = await api.POST(
        '/api/establishments/{establishment_id}/course-types/{course_type_id}/restore',
        { ...typePath(id, courseTypeId), body: { expected, previous } },
      )
      if (response.ok) return
      throw new ApiRequestError(response.status, error)
    },
  })

  return { create, replace, remove, restore }
}
