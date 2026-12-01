import { useQuery } from '@tanstack/react-query'
import { ApiRequestError, api } from '@/api/client'
import type { components } from '@/api/schema'

export type Establishment = components['schemas']['EstablishmentResponse']

export const establishmentsQueryKey = ['establishments'] as const

/** Établissements du compte connecté (`GET /api/establishments`), triés par nom. */
export function useEstablishments() {
  return useQuery({
    queryKey: establishmentsQueryKey,
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/establishments')
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    staleTime: 60_000,
  })
}

/** Sections d'un établissement : chaque page vit sous `/e/{id}/{section}`. */
export type Section = 'mois' | 'etablissement'

export function establishmentPath(id: number, section: Section = 'mois'): string {
  return `/e/${id}/${section}`
}

/** Onglet Réglages de la page Établissement. */
export function settingsPath(id: number): string {
  return `${establishmentPath(id, 'etablissement')}?onglet=reglages`
}

/**
 * Où l'on entre dans un établissement : ses mois de planification, ou l'onglet Réglages
 * tant qu'il n'est pas réglé (pays non saisi, `configured` calculé par le serveur).
 */
export function entryPath(establishment: Establishment): string {
  return establishment.configured ? establishmentPath(establishment.id) : settingsPath(establishment.id)
}

/** Logo (PNG) de l'établissement ; la version change à chaque envoi. `null` sans logo. */
export function logoUrl(establishment: Establishment): string | null {
  if (establishment.logo_version === null) return null
  return `/api/establishments/${establishment.id}/logo?v=${encodeURIComponent(establishment.logo_version)}`
}

/** Identifiant d'URL (`:establishmentId`) s'il désigne un établissement de la liste. */
export function findEstablishment(
  list: readonly Establishment[],
  param: string | undefined,
): Establishment | undefined {
  if (param === undefined || !/^[1-9][0-9]*$/.test(param)) return undefined
  return list.find((e) => String(e.id) === param)
}

// Mémorisation dans le navigateur (jamais côté serveur ni dans un état global) :
// le stockage peut être indisponible (navigation privée, données bloquées).
const LAST_KEY = 'edt.lastEstablishmentId'

export function rememberEstablishment(id: number): void {
  try {
    window.localStorage.setItem(LAST_KEY, String(id))
  } catch {
    // Sans mémorisation, `/` proposera le choix.
  }
}

function lastEstablishmentId(): string | null {
  try {
    return window.localStorage.getItem(LAST_KEY)
  } catch {
    return null
  }
}

/**
 * Établissement où mène `/` : le dernier mémorisé s'il est encore ouvert au compte,
 * sinon le seul, sinon aucun (la page « Choix de l'établissement » décide).
 */
export function resolveEstablishment(list: readonly Establishment[]): Establishment | undefined {
  const last = findEstablishment(list, lastEstablishmentId() ?? undefined)
  if (last) return last
  return list.length === 1 ? list[0] : undefined
}
