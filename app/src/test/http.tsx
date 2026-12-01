import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter, useLocation } from 'react-router'
import { vi } from 'vitest'

type Handler = (request: Request) => Response

/** Réponses simulées par « MÉTHODE /chemin » ; toute autre requête reçoit un 404. */
export function mockApi(routes: Record<string, Handler>) {
  const fetchMock = vi.mocked(globalThis.fetch)
  fetchMock.mockImplementation(async (input) => {
    const request = input as Request
    const key = `${request.method} ${new URL(request.url).pathname}`
    const handler = routes[key]
    return handler
      ? handler(request)
      : json(404, { code: 'RESSOURCE_INTROUVABLE', params: {}, details: [] })
  })
  return fetchMock
}

export function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

export function apiError(status: number, code: string, params: Record<string, unknown> = {}) {
  return () => json(status, { code, params, details: [] })
}

export const noContent = () => new Response(null, { status: 204 })

export const SESSION = { username: 'julien', expires_at: '2026-11-30T03:00:00Z' }

export const LYON = { id: 1, name: 'Alliance de Lyon', configured: true, logo_version: null }
export const NICE = { id: 2, name: 'Alliance de Nice', configured: true, logo_version: null }

/** Affiche le chemin courant du routeur, pour vérifier les redirections. */
export function LocationProbe() {
  const location = useLocation()
  return <output data-testid="location">{`${location.pathname}${location.search}`}</output>
}

export function newQueryClient() {
  return new QueryClient({ defaultOptions: { queries: { retry: false } } })
}

export function renderWithProviders(
  ui: ReactNode,
  { entry = '/', queryClient = newQueryClient() }: { entry?: string; queryClient?: QueryClient } = {},
) {
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[entry]}>
        {ui}
        <LocationProbe />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return queryClient
}
