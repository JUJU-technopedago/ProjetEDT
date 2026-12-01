import { screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { LYON, SESSION, apiError, json, mockApi, renderWithProviders } from '../test/http'
import { api, setEstablishmentNotFoundHandler, setUnauthenticatedHandler } from './client'

describe('intercepteur 401', () => {
  const handler = vi.fn()

  afterEach(() => {
    handler.mockReset()
  })

  it('SESSION_EXPIREE sur un appel protégé déclenche la redirection', async () => {
    setUnauthenticatedHandler(handler)
    mockApi({ 'GET /api/health': apiError(401, 'SESSION_EXPIREE') })

    await api.GET('/api/health')

    expect(handler).toHaveBeenCalledWith('SESSION_EXPIREE')
  })

  it("aucune redirection pour un 401 de l'appel de connexion", async () => {
    setUnauthenticatedHandler(handler)
    mockApi({ 'POST /api/auth/login': apiError(401, 'NON_AUTHENTIFIE') })

    await api.POST('/api/auth/login', { body: { username: 'julien', password: 'x' } })

    expect(handler).not.toHaveBeenCalled()
  })

  it('aucune redirection pour un autre code 401', async () => {
    setUnauthenticatedHandler(handler)
    mockApi({ 'GET /api/health': apiError(401, 'IDENTIFIANTS_INCORRECTS') })

    await api.GET('/api/health')

    expect(handler).not.toHaveBeenCalled()
  })

  it("dans l'application : /login?next=<chemin courant>", async () => {
    let expired = false
    mockApi({
      'GET /api/auth/session': () =>
        expired ? apiError(401, 'SESSION_EXPIREE')() : json(200, SESSION),
      'GET /api/health': apiError(401, 'SESSION_EXPIREE'),
      'GET /api/establishments': () => json(200, [LYON]),
    })
    renderWithProviders(<App />, { entry: '/e/1/etablissement?onglet=a' })
    expect(await screen.findByRole('heading', { level: 1, name: 'Établissement' })).toBeTruthy()

    // La session expire : le prochain appel protégé reçoit 401 SESSION_EXPIREE.
    expired = true
    await api.GET('/api/health')

    expect(await screen.findByRole('button', { name: 'Se connecter' })).toBeTruthy()
    expect(screen.getByTestId('location').textContent).toBe(
      `/login?next=${encodeURIComponent('/e/1/etablissement?onglet=a')}`,
    )
  })
})

describe('intercepteur 404 ETABLISSEMENT_INTROUVABLE', () => {
  const handler = vi.fn()

  afterEach(() => {
    handler.mockReset()
  })

  it("accès retiré : le gestionnaire est appelé", async () => {
    setEstablishmentNotFoundHandler(handler)
    mockApi({ 'GET /api/establishments/2/settings': apiError(404, 'ETABLISSEMENT_INTROUVABLE') })

    await api.GET('/api/establishments/{establishment_id}/settings', { params: { path: { establishment_id: 2 } } })

    expect(handler).toHaveBeenCalledTimes(1)
  })

  it('autre 404 : rien', async () => {
    setEstablishmentNotFoundHandler(handler)
    mockApi({ 'GET /api/establishments/2/logo': apiError(404, 'RESSOURCE_INTROUVABLE') })

    await api.GET('/api/establishments/{establishment_id}/logo', { params: { path: { establishment_id: 2 } } })

    expect(handler).not.toHaveBeenCalled()
  })
})
