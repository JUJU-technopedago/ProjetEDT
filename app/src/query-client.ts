import { MutationCache, QueryClient, type QueryClientConfig } from '@tanstack/react-query'
import { toastSaveFailed } from '@/components/toasts'

declare module '@tanstack/react-query' {
  interface Register {
    mutationMeta: {
      /** La mutation affiche elle-même son erreur (connexion, déconnexion) : pas de Toast global. */
      ownErrorMessage?: boolean
    }
  }
}

function errorStatus(error: unknown): number | undefined {
  const status = typeof error === 'object' && error !== null ? (error as { status?: unknown }).status : undefined
  return typeof status === 'number' ? status : undefined
}

/**
 * Vrai si l'échec relève du Toast global : erreur réseau ou inconnue (sans statut HTTP
 * numérique) ou erreur serveur (5xx). Les 4xx (401 déjà redirigé, 409/422 avec leur
 * propre message) en sont exclues.
 */
export function isSaveFailure(error: unknown): boolean {
  const status = errorStatus(error)
  return status === undefined || status >= 500
}

/**
 * Client TanStack Query de l'application. Une mutation en échec réseau ou 5xx affiche le
 * Toast « Enregistrement impossible. Réessayer. » (un seul à la fois) ; rien n'est vidé :
 * les valeurs saisies restent dans les formulaires.
 *
 * Contrat : une `mutationFn` lève `ApiRequestError(status)` (`@/api/client`) pour tout échec
 * HTTP, afin que les 4xx (401, 409, 422…) ne déclenchent pas ce Toast. Une mutation qui
 * affiche elle-même son erreur pose `meta: { ownErrorMessage: true }`.
 */
export function createQueryClient(config: QueryClientConfig = {}) {
  return new QueryClient({
    ...config,
    mutationCache: new MutationCache({
      onError: (error, _variables, _context, mutation) => {
        if (mutation.meta?.ownErrorMessage) return
        if (isSaveFailure(error)) toastSaveFailed()
      },
    }),
  })
}
