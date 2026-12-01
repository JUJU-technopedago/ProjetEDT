import createClient, { type Middleware } from 'openapi-fetch'
import type { paths } from './schema'

/** Client unique de l'API, typé par le contrat généré (`schema.d.ts`). */
export const api = createClient<paths>({ baseUrl: '' })

export const LOGIN_SCHEMA_PATH = '/api/auth/login'

/** Codes qui renvoient vers l'écran de connexion. */
const SESSION_CODES = new Set(['NON_AUTHENTIFIE', 'SESSION_EXPIREE'])

/** Corps d'erreur commun du serveur (`{code, params, details}`). */
export type ApiError = {
  code: string
  params: Record<string, unknown>
  details: unknown[]
}

export function isApiError(value: unknown): value is ApiError {
  return (
    typeof value === 'object' &&
    value !== null &&
    typeof (value as { code?: unknown }).code === 'string'
  )
}

/** Échec d'un appel à l'API, avec son statut HTTP (à lever dans les `mutationFn`). */
export class ApiRequestError extends Error {
  readonly status: number
  readonly body: unknown

  constructor(status: number, body: unknown = undefined) {
    super(`api ${status}`)
    this.status = status
    this.body = body
  }
}

type UnauthenticatedHandler = (code: string) => void

/** Vrai pour l'écran de connexion (casse et « / » finaux ignorés). */
export function isLoginPath(pathname: string): boolean {
  return pathname.replace(/\/+$/, '').toLowerCase() === '/login'
}

let onUnauthenticated: UnauthenticatedHandler = () => {
  if (isLoginPath(window.location.pathname)) return
  const next = `${window.location.pathname}${window.location.search}${window.location.hash}`
  window.location.assign(`/login?next=${encodeURIComponent(next)}`)
}

/** Remplace la redirection par défaut (rechargement complet) par celle du routeur. */
export function setUnauthenticatedHandler(handler: UnauthenticatedHandler): void {
  onUnauthenticated = handler
}

/** Renvoie vers `/login?next=…` sur session absente ou expirée, jamais pour la connexion elle-même. */
const sessionInterceptor: Middleware = {
  async onResponse({ response, schemaPath }) {
    if (response.status !== 401 || schemaPath === LOGIN_SCHEMA_PATH) return undefined
    let body: unknown
    try {
      body = await response.clone().json()
    } catch {
      return undefined
    }
    if (isApiError(body) && SESSION_CODES.has(body.code)) onUnauthenticated(body.code)
    return undefined
  },
}

api.use(sessionInterceptor)

type EstablishmentNotFoundHandler = () => void

let onEstablishmentNotFound: EstablishmentNotFoundHandler = () => {
  window.location.assign('/')
}

/** Remplace le retour par défaut (rechargement complet de `/`) par celui du routeur. */
export function setEstablishmentNotFoundHandler(handler: EstablishmentNotFoundHandler): void {
  onEstablishmentNotFound = handler
}

/**
 * Accès à l'établissement retiré (ou établissement disparu) en cours de session : toute
 * réponse `404 ETABLISSEMENT_INTROUVABLE` ramène à `/`, comme le 401 ramène à la connexion.
 */
const establishmentInterceptor: Middleware = {
  async onResponse({ response }) {
    if (response.status !== 404) return undefined
    let body: unknown
    try {
      body = await response.clone().json()
    } catch {
      return undefined
    }
    if (isApiError(body) && body.code === 'ETABLISSEMENT_INTROUVABLE') onEstablishmentNotFound()
    return undefined
  },
}

api.use(establishmentInterceptor)
