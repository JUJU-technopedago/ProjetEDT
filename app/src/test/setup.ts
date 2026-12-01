import { cleanup } from '@testing-library/react'
import { afterEach, beforeEach, vi } from 'vitest'

// openapi-fetch capture `fetch` à la création du client : le simulacre est posé avant tout import.
globalThis.fetch = vi.fn() as unknown as typeof fetch

// Le client appelle des URL relatives (`/api/...`) : les résoudre sur l'origine de jsdom.
const NativeRequest = globalThis.Request
globalThis.Request = class extends NativeRequest {
  constructor(input: RequestInfo | URL, init?: RequestInit) {
    super(typeof input === 'string' ? new URL(input, window.location.origin) : input, init)
  }
} as typeof Request

// Importé après la pose du simulacre (import dynamique : les imports statiques sont remontés).
const { setEstablishmentNotFoundHandler, setUnauthenticatedHandler } = await import('../api/client')
const { resetPageTitleFocus } = await import('../features/shell/page-focus')

beforeEach(() => {
  vi.mocked(globalThis.fetch).mockReset()
  // Par défaut, pas de rechargement de page (non pris en charge par jsdom) ;
  // l'application et les tests qui le vérifient installent leur propre gestionnaire.
  setUnauthenticatedHandler(() => {})
  setEstablishmentNotFoundHandler(() => {})
  // Dernier établissement mémorisé : aucun d'un test à l'autre.
  window.localStorage.clear()
  // Chaque rendu repart d'un premier chargement (focus du <h1> seulement après navigation).
  resetPageTitleFocus()
})

afterEach(() => {
  cleanup()
})
