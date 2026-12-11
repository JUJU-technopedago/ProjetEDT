import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiRequestError, api } from '@/api/client'
import type { components } from '@/api/schema'
import { tabsQueryKey, toastIfSaveFailed } from '@/features/establishment/establishment-api'
import { holidaysQueryKey } from '@/features/establishment/holidays-api'
import { establishmentsQueryKey } from '@/features/establishments/establishments'

export type MonthList = components['schemas']['MonthListResponse']
export type MonthListItem = components['schemas']['MonthListItem']
export type MissingPrerequisite = components['schemas']['CreateBlocked']['missing'][number]
export type MonthPreview = components['schemas']['PreviewResponse']
export type SessionPreview = components['schemas']['SessionPreviewResponse']
export type CreateMonthBody = components['schemas']['CreateMonthRequest']
export type PlanningMonth = components['schemas']['MonthResponse']
export type MonthSession = components['schemas']['MonthSessionResponse']
export type MonthTab = components['schemas']['MonthTabResponse']
export type MonthTabName = MonthTab['tab']
export type MonthStatus = PlanningMonth['status']

// Sous la clé des établissements : invalider la liste rafraîchit aussi les mois.
export const monthsQueryKey = (id: number) => [...establishmentsQueryKey, id, 'planning-months'] as const
export const monthQueryKey = (id: number, month: string) => [...monthsQueryKey(id), 'month', month] as const
const previewQueryKey = (id: number, month: string, starts: Record<number, string>) =>
  [...monthsQueryKey(id), 'preview', month, starts] as const

const path = (id: number) => ({ params: { path: { establishment_id: id } } })

/** Mois de l'établissement, du plus récent au plus ancien, et ce qui empêche d'en créer un. */
export function useMonths(id: number) {
  return useQuery({
    queryKey: monthsQueryKey(id),
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/establishments/{establishment_id}/planning-months', path(id))
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
  })
}

/** Page d'un mois : en-tête, sessions figées, onglets et raison de « Générer le planning ». */
export function useMonth(id: number, month: string, enabled = true) {
  return useQuery({
    queryKey: monthQueryKey(id, month),
    queryFn: async () => {
      const { data, error, response } = await api.GET(
        '/api/establishments/{establishment_id}/planning-months/{month}',
        { params: { path: { establishment_id: id, month } } },
      )
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    enabled,
    retry: false,
  })
}

/**
 * Sessions proposées par le serveur pour `month` (début par défaut ou `starts`, fin, refus
 * hors mois) et état des jours fériés de l'année ; relu à chaque changement, rien n'est
 * enregistré. Le résultat précédent reste affiché pendant la demande suivante.
 */
export function useMonthPreview(id: number, month: string, starts: Record<number, string>, enabled: boolean) {
  return useQuery({
    queryKey: previewQueryKey(id, month, starts),
    queryFn: async () => {
      const { data, error, response } = await api.POST('/api/establishments/{establishment_id}/planning-months/preview', {
        ...path(id),
        body: {
          month,
          starts: Object.entries(starts).map(([courseTypeId, start]) => ({
            course_type_id: Number(courseTypeId),
            start_date: start,
          })),
        },
      })
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    enabled,
    placeholderData: keepPreviousData,
    retry: false,
  })
}

/** Création d'un mois ; un refus (409, 422) est affiché par le dialogue. */
export function useCreateMonth(id: number) {
  const queryClient = useQueryClient()
  return useMutation({
    meta: { ownErrorMessage: true },
    onError: (error: unknown) => {
      toastIfSaveFailed(error)
      // Refus (mois créé entre-temps…) : la liste est relue (mois grisé, prérequis).
      return queryClient.invalidateQueries({ queryKey: monthsQueryKey(id), exact: true })
    },
    mutationFn: async (body: CreateMonthBody) => {
      const { data, error, response } = await api.POST('/api/establishments/{establishment_id}/planning-months', {
        ...path(id),
        body,
      })
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    onSuccess: (created: PlanningMonth) => {
      queryClient.setQueryData(monthQueryKey(id, created.month), created)
      return queryClient.invalidateQueries({ queryKey: monthsQueryKey(id), exact: true })
    },
  })
}

/** « Charger les jours fériés de {année} » : le chargement existant (story 2.6). */
export function useLoadHolidays(id: number) {
  const queryClient = useQueryClient()
  return useMutation({
    meta: { ownErrorMessage: true },
    onError: toastIfSaveFailed,
    mutationFn: async (year: number) => {
      const { data, error, response } = await api.GET('/api/establishments/{establishment_id}/holidays', {
        params: { path: { establishment_id: id }, query: { year } },
      })
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    onSuccess: (data) => {
      queryClient.setQueryData(holidaysQueryKey(id, data.year), data)
      void queryClient.invalidateQueries({ queryKey: tabsQueryKey(id) })
      return queryClient.invalidateQueries({ queryKey: [...monthsQueryKey(id), 'preview'] })
    },
  })
}
