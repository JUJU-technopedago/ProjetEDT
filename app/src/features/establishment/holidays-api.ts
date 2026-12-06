import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiRequestError, api } from '@/api/client'
import type { components } from '@/api/schema'
import { establishmentsQueryKey } from '@/features/establishments/establishments'
import { tabsQueryKey, toastIfSaveFailed } from './establishment-api'

export type HolidayYear = components['schemas']['HolidayYearResponse']
export type Holiday = components['schemas']['HolidayResponse']
export type HolidayAdd = components['schemas']['HolidayAddRequest']
export type DeletedHoliday = components['schemas']['DeletedHolidayResponse']

/** Sous la clé de l'établissement : changer de pays (réglages) relit aussi les fériés. */
const allHolidaysQueryKey = (id: number) => [...establishmentsQueryKey, id, 'holidays'] as const
export const holidaysQueryKey = (id: number, year: number) => [...allHolidaysQueryKey(id), year] as const

const path = (id: number) => ({ params: { path: { establishment_id: id } } })
const dayPath = (id: number, day: string) => ({ params: { path: { establishment_id: id, day } } })

/**
 * Liste effective d'une année. La première ouverture d'une année la charge depuis la source
 * (côté serveur) : l'état de l'onglet est relu ensuite.
 */
export function useHolidays(id: number, year: number, enabled = true) {
  const queryClient = useQueryClient()
  return useQuery({
    queryKey: holidaysQueryKey(id, year),
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/establishments/{establishment_id}/holidays', {
        params: { path: { establishment_id: id }, query: { year } },
      })
      if (!data) throw new ApiRequestError(response.status, error)
      void queryClient.invalidateQueries({ queryKey: tabsQueryKey(id) })
      return data
    },
    enabled,
  })
}

/**
 * Écritures sur les jours fériés : chaque route renvoie la liste effective de l'année
 * concernée, posée dans le cache ; les autres années en cache sont relues (une période peut
 * déborder sur l'année suivante, et les rappels couvrent deux années). Un refus (4xx) est
 * affiché par l'appelant ; un échec réseau ou 5xx garde le Toast commun. L'état des onglets
 * est relu après chaque écriture.
 */
export function useHolidayMutations(id: number) {
  const queryClient = useQueryClient()
  const options = {
    meta: { ownErrorMessage: true },
    onError: toastIfSaveFailed,
    onSuccess: (data: HolidayYear) => {
      queryClient.setQueryData(holidaysQueryKey(id, data.year), data)
      void queryClient.invalidateQueries({
        queryKey: allHolidaysQueryKey(id),
        predicate: (query) => query.queryKey[query.queryKey.length - 1] !== data.year,
        // Relues tout de suite, même hors de l'écran : aucune liste périmée en revenant à une année.
        refetchType: 'all',
      })
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: tabsQueryKey(id) }),
  }
  const unwrap = ({ data, error, response }: { data?: HolidayYear; error?: unknown; response: Response }) => {
    if (data) return data
    throw new ApiRequestError(response.status, error)
  }

  /** « Recharger depuis la source » : les corrections sont gardées. */
  const reload = useMutation({
    ...options,
    mutationFn: async (year: number) =>
      unwrap(
        await api.POST('/api/establishments/{establishment_id}/holidays/reload', {
          params: { path: { establishment_id: id }, query: { year } },
        }),
      ),
  })

  /** « Un jour » (`end_date` nul) ou « Une période ». */
  const add = useMutation({
    ...options,
    mutationFn: async (body: HolidayAdd) =>
      unwrap(await api.POST('/api/establishments/{establishment_id}/holidays/manual', { ...path(id), body })),
  })

  /** Corrige (source) ou modifie (ajout à la main) le nom et le jour. */
  const update = useMutation({
    ...options,
    mutationFn: async ({ holiday, name, date }: { holiday: Holiday; name: string; date: string }) =>
      unwrap(
        holiday.origin === 'manual'
          ? await api.PUT('/api/establishments/{establishment_id}/holidays/manual/{day}', {
              ...dayPath(id, holiday.key),
              body: { name, date },
            })
          : await api.PUT('/api/establishments/{establishment_id}/holidays/source/{day}', {
              ...dayPath(id, holiday.key),
              body: { name, date },
            }),
      ),
  })

  /** Supprime une date de la source (« Recharger » ne la rend pas) ou retire un ajout à la main. */
  const remove = useMutation({
    ...options,
    mutationFn: async (holiday: Holiday) =>
      unwrap(
        holiday.origin === 'manual'
          ? await api.DELETE('/api/establishments/{establishment_id}/holidays/manual/{day}', dayPath(id, holiday.key))
          : await api.DELETE('/api/establishments/{establishment_id}/holidays/source/{day}', dayPath(id, holiday.key)),
      ),
  })

  /** Valide telle quelle une date « à confirmer ». */
  const confirm = useMutation({
    ...options,
    mutationFn: async (holiday: Holiday) =>
      unwrap(
        await api.POST('/api/establishments/{establishment_id}/holidays/source/{day}/confirm', dayPath(id, holiday.key)),
      ),
  })

  /** « Décaler d'un jour » : le serveur déplace et confirme tout le bloc « à confirmer » de la date. */
  const shift = useMutation({
    ...options,
    mutationFn: async ({ holiday, days }: { holiday: Holiday; days: -1 | 1 }) =>
      unwrap(
        await api.POST('/api/establishments/{establishment_id}/holidays/source/{day}/shift', {
          ...dayPath(id, holiday.key),
          body: { days },
        }),
      ),
  })

  /** « Rétablir » une date supprimée ou « Revenir à la source » une date corrigée (par sa date d'origine). */
  const revert = useMutation({
    ...options,
    mutationFn: async (key: string) =>
      unwrap(
        await api.DELETE('/api/establishments/{establishment_id}/holidays/source/{day}/override', dayPath(id, key)),
      ),
  })

  return { reload, add, update, remove, confirm, shift, revert }
}
