import { screen, waitFor } from '@testing-library/react'
import { Route, Routes } from 'react-router'
import { describe, expect, it } from 'vitest'
import {
  SESSION,
  apiError,
  json,
  mockApi,
  newQueryClient,
  renderWithProviders,
} from '../../test/http'
import { RequireSession } from './RequireSession'
import { sessionQueryKey } from './session'

function renderGuarded(queryClient = newQueryClient()) {
  renderWithProviders(
    <Routes>
      <Route path="/login" element={<p>page connexion</p>} />
      <Route
        path="*"
        element={
          <RequireSession>
            <p>contenu protégé</p>
          </RequireSession>
        }
      />
    </Routes>,
    { entry: '/etablissement?onglet=a', queryClient },
  )
}

describe('RequireSession', () => {
  it('session valide : affiche le contenu', async () => {
    mockApi({ 'GET /api/auth/session': () => json(200, SESSION) })
    renderGuarded()

    expect(await screen.findByText('contenu protégé')).toBeTruthy()
  })

  it('401 : renvoie vers la connexion en gardant le chemin', async () => {
    mockApi({ 'GET /api/auth/session': apiError(401, 'NON_AUTHENTIFIE') })
    renderGuarded()

    expect(await screen.findByText('page connexion')).toBeTruthy()
    expect(screen.getByTestId('location').textContent).toBe(
      `/login?next=${encodeURIComponent('/etablissement?onglet=a')}`,
    )
  })

  it('500 : serveur indisponible', async () => {
    mockApi({ 'GET /api/auth/session': apiError(500, 'ERREUR_INTERNE') })
    renderGuarded()

    expect((await screen.findByRole('alert')).textContent).toBe(
      'Serveur indisponible. Réessayer plus tard.',
    )
  })

  it('session en cache et rafraîchissement en échec : le contenu reste affiché', async () => {
    const fetchMock = mockApi({ 'GET /api/auth/session': apiError(500, 'ERREUR_INTERNE') })
    const queryClient = newQueryClient()
    queryClient.setQueryData(sessionQueryKey, SESSION)
    renderGuarded(queryClient)
    expect(screen.getByText('contenu protégé')).toBeTruthy()

    await queryClient.refetchQueries({ queryKey: sessionQueryKey })

    await waitFor(() => expect(fetchMock).toHaveBeenCalled())
    expect(queryClient.getQueryState(sessionQueryKey)?.status).toBe('error')
    expect(screen.getByText('contenu protégé')).toBeTruthy()
    expect(screen.queryByRole('alert')).toBeNull()
  })
})
