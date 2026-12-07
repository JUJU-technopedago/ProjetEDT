import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiRequestError, api, isApiError } from '@/api/client'
import type { components } from '@/api/schema'
import { toastSaveFailed } from '@/components/toasts'
import { establishmentsQueryKey } from '@/features/establishments/establishments'
import { t } from '@/i18n'
import { formatCountry, formatDuration } from '@/lib/format'
import { isSaveFailure } from '@/query-client'

export type Settings = components['schemas']['SettingsResponse']
export type SettingsInput = components['schemas']['SettingsRequest']
export type TabStatus = components['schemas']['TabStatusResponse']
export type TabName = TabStatus['tab']
export type TabState = TabStatus['state']
export type Country = components['schemas']['CountryResponse']

// Sous la clé de la liste : invalider la liste rafraîchit aussi réglages et onglets.
export const settingsQueryKey = (id: number) => [...establishmentsQueryKey, id, 'settings'] as const
export const tabsQueryKey = (id: number) => [...establishmentsQueryKey, id, 'tabs'] as const
const countriesQueryKey = ['countries'] as const

const path = (id: number) => ({ params: { path: { establishment_id: id } } })

export function useSettings(id: number) {
  return useQuery({
    queryKey: settingsQueryKey(id),
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/establishments/{establishment_id}/settings', path(id))
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
  })
}

export function useTabs(id: number) {
  return useQuery({
    queryKey: tabsQueryKey(id),
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/establishments/{establishment_id}/tabs', path(id))
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
  })
}

/** Pays pris en charge (et zones de la France), référentiel figé du serveur. */
export function useCountries() {
  return useQuery({
    queryKey: countriesQueryKey,
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/countries')
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    staleTime: Infinity,
  })
}

/** Toast commun « Enregistrement impossible » pour un échec réseau ou 5xx seulement. */
export function toastIfSaveFailed(error: unknown) {
  if (isSaveFailure(error)) toastSaveFailed()
}

/** Rafraîchit la liste (marque), les réglages et les onglets de l'établissement. */
function useRefresh() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: establishmentsQueryKey })
}

export function useSaveSettings(id: number) {
  const refresh = useRefresh()
  return useMutation({
    mutationFn: async (body: SettingsInput) => {
      const { data, error, response } = await api.PUT('/api/establishments/{establishment_id}/settings', {
        ...path(id),
        body,
      })
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    // Refus (422, ou 409 pour un pas de saisie incompatible) affiché sous le champ par le
    // formulaire ; seul l'échec réseau ou 5xx garde le Toast commun. La saisie n'est jamais vidée.
    meta: { ownErrorMessage: true },
    onError: toastIfSaveFailed,
    onSuccess: refresh,
  })
}

/** Type du fichier ; s'il est vide (fréquent pour un `.svg`), déduit de l'extension. */
export function logoMediaType(file: File): string {
  if (file.type) return file.type
  const name = file.name.toLowerCase()
  if (name.endsWith('.svg')) return 'image/svg+xml'
  if (name.endsWith('.png')) return 'image/png'
  return 'application/octet-stream'
}

export function useUploadLogo(id: number) {
  const refresh = useRefresh()
  return useMutation({
    mutationFn: async (file: File) => {
      // Corps binaire, tel quel : le serveur valide le format (PNG, SVG) et le poids.
      const bytes = await file.arrayBuffer()
      const { error, response } = await api.PUT('/api/establishments/{establishment_id}/logo', {
        ...path(id),
        body: bytes as unknown as string,
        bodySerializer: (body: unknown) => body as BodyInit,
        headers: { 'Content-Type': logoMediaType(file) },
      })
      if (response.ok) return
      throw new ApiRequestError(response.status, error)
    },
    // Refus (422) affiché sous le champ par le formulaire ; seul l'échec réseau ou 5xx
    // garde le Toast commun. La saisie n'est jamais vidée.
    meta: { ownErrorMessage: true },
    onError: toastIfSaveFailed,
    onSuccess: refresh,
  })
}

export function useRemoveLogo(id: number) {
  const refresh = useRefresh()
  return useMutation({
    mutationFn: async () => {
      const { error, response } = await api.DELETE('/api/establishments/{establishment_id}/logo', path(id))
      if (response.ok) return
      throw new ApiRequestError(response.status, error)
    },
    // Refus (422) affiché sous le champ par le formulaire ; seul l'échec réseau ou 5xx
    // garde le Toast commun. La saisie n'est jamais vidée.
    meta: { ownErrorMessage: true },
    onError: toastIfSaveFailed,
    onSuccess: refresh,
  })
}

/** Code et paramètres d'un refus du serveur (`422 {code, params}`, ou un autre statut de
 * `statuses`), sinon `null`. */
export function refusal(
  error: unknown,
  statuses: readonly number[] = [422],
): { code: string; params: Record<string, string | number> } | null {
  if (!(error instanceof ApiRequestError) || !statuses.includes(error.status) || !isApiError(error.body)) return null
  const params = Object.fromEntries(
    Object.entries(error.body.params).filter(
      (entry): entry is [string, string | number] => typeof entry[1] === 'string' || typeof entry[1] === 'number',
    ),
  )
  return { code: error.body.code, params }
}

/** Durée `…_minutes` mise en forme, ou `undefined` s'il n'en est pas une. */
function formatMinutesParam(key: string, value: unknown): string | undefined {
  if (typeof value !== 'number' || !Number.isInteger(value) || value < 0) return undefined
  return key.endsWith('_minutes') ? formatDuration(value) : undefined
}

/**
 * Texte d'un code du catalogue. Paramètres mis en forme par leur nom : `country_code` →
 * nom du pays, `…_minutes` → durée (« 60 h »).
 */
export function codeText(code: string, params: Record<string, unknown> = {}): string {
  const values: Record<string, string | number> = {}
  for (const [key, value] of Object.entries(params)) {
    const minutes = formatMinutesParam(key, value)
    if (key === 'country_code' && typeof value === 'string') values[key] = formatCountry(value)
    else if (minutes !== undefined) values[key] = minutes
    else if (typeof value === 'string' || typeof value === 'number') values[key] = value
  }
  return t(`codes.${code}`, values)
}

/** Refus du serveur (422 règle, 409 conflit) rattaché à un champ : texte du code. */
export type FieldError = { field: string; text: string }

export function fieldError(error: unknown): FieldError | null {
  if (!(error instanceof ApiRequestError) || (error.status !== 422 && error.status !== 409)) return null
  if (!isApiError(error.body)) return null
  const field = typeof error.body.params.field === 'string' ? error.body.params.field : ''
  return { field, text: codeText(error.body.code, error.body.params) }
}
