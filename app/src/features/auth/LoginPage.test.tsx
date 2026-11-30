import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { describe, expect, it } from 'vitest'
import { Toaster } from '@/components/ui/sonner'
import { createQueryClient } from '@/query-client'
import { SESSION, apiError, json, mockApi, noContent, renderWithProviders } from '../../test/http'
import { LoginPage } from './LoginPage'

const NO_SESSION = apiError(401, 'NON_AUTHENTIFIE')

function renderLogin(entry: string) {
  renderWithProviders(
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/etablissement" element={<p>page établissement</p>} />
      <Route path="/" element={<p>page accueil</p>} />
    </Routes>,
    { entry },
  )
}

async function submit(username: string, password: string) {
  const user = userEvent.setup()
  await user.type(screen.getByLabelText('Identifiant'), username)
  await user.type(screen.getByLabelText('Mot de passe'), password)
  await user.click(screen.getByRole('button', { name: 'Se connecter' }))
}

describe('LoginPage', () => {
  it('identifiants faux : message unique, mot de passe vidé, identifiant gardé', async () => {
    const fetchMock = mockApi({
      'GET /api/auth/session': NO_SESSION,
      'POST /api/auth/login': apiError(401, 'IDENTIFIANTS_INCORRECTS'),
    })
    renderLogin('/login?next=/etablissement')

    await submit('julien', 'mauvais-mot-de-passe')

    expect((await screen.findByRole('alert')).textContent).toBe(
      'Identifiant ou mot de passe incorrect',
    )
    expect(screen.getByLabelText<HTMLInputElement>('Mot de passe').value).toBe('')
    expect(screen.getByLabelText<HTMLInputElement>('Identifiant').value).toBe('julien')
    expect(screen.queryByText('page établissement')).toBeNull()
    const login = fetchMock.mock.calls
      .map(([input]) => input as Request)
      .find((r) => new URL(r.url).pathname === '/api/auth/login')
    expect(login?.method).toBe('POST')
  })

  it("identifiants faux : message propre, pas de Toast global d'enregistrement", async () => {
    mockApi({
      'GET /api/auth/session': NO_SESSION,
      'POST /api/auth/login': apiError(401, 'IDENTIFIANTS_INCORRECTS'),
    })
    renderWithProviders(
      <>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
        </Routes>
        <Toaster />
      </>,
      { entry: '/login', queryClient: createQueryClient() },
    )

    await submit('julien', 'mauvais-mot-de-passe')

    expect((await screen.findByRole('alert')).textContent).toBe(
      'Identifiant ou mot de passe incorrect',
    )
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(screen.queryByText('Enregistrement impossible. Réessayer.')).toBeNull()
  })

  it('trop de tentatives : message avec le délai', async () => {
    mockApi({
      'GET /api/auth/session': NO_SESSION,
      'POST /api/auth/login': apiError(429, 'TROP_DE_TENTATIVES', { wait_minutes: 15 }),
    })
    renderLogin('/login')

    await submit('julien', 'cheval-agrafe-correct-batterie')

    expect((await screen.findByRole('alert')).textContent).toBe(
      'Trop de tentatives de connexion. Réessayer dans 15 min.',
    )
  })

  it('échec inattendu : message générique', async () => {
    mockApi({
      'GET /api/auth/session': NO_SESSION,
      'POST /api/auth/login': () => json(500, { code: 'ERREUR_INTERNE', params: {}, details: [] }),
    })
    renderLogin('/login')

    await submit('julien', 'cheval-agrafe-correct-batterie')

    expect((await screen.findByRole('alert')).textContent).toBe('Connexion impossible. Réessayer.')
  })

  it('connexion réussie : retour au chemin interne demandé', async () => {
    mockApi({ 'GET /api/auth/session': NO_SESSION, 'POST /api/auth/login': noContent })
    renderLogin('/login?next=/etablissement')

    await submit('julien', 'cheval-agrafe-correct-batterie')

    expect(await screen.findByText('page établissement')).toBeTruthy()
  })

  it('connexion réussie : un next externe ramène à /', async () => {
    mockApi({ 'GET /api/auth/session': NO_SESSION, 'POST /api/auth/login': noContent })
    renderLogin(`/login?next=${encodeURIComponent('//evil.com')}`)

    await submit('julien', 'cheval-agrafe-correct-batterie')

    await waitFor(() => expect(screen.getByText('page accueil')).toBeTruthy())
  })

  it('déjà connecté : redirection vers next sans formulaire', async () => {
    mockApi({ 'GET /api/auth/session': () => json(200, SESSION) })
    renderLogin('/login?next=/etablissement')

    expect(await screen.findByText('page établissement')).toBeTruthy()
    expect(screen.queryByLabelText('Mot de passe')).toBeNull()
  })
})
