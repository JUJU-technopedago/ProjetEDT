import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App from '@/App'
import { LYON, NICE, SESSION, json, mockApi, noContent, renderWithProviders } from '@/test/http'
import { establishmentsQueryKey, resolveEstablishment } from './establishments'

const LAST_KEY = 'edt.lastEstablishmentId'

function signedIn(establishments: { id: number; name: string }[]) {
  return mockApi({
    'GET /api/auth/session': () => json(200, SESSION),
    'GET /api/establishments': () => json(200, establishments),
    'POST /api/auth/logout': noContent,
  })
}

const location = () => screen.getByTestId('location').textContent

describe('résolution de /', () => {
  it('un seul établissement : entrée directe, marque à son nom', async () => {
    signedIn([LYON])
    renderWithProviders(<App />, { entry: '/' })

    expect(await screen.findByRole('heading', { level: 1, name: 'Mois de planification' })).toBeTruthy()
    expect(location()).toBe('/e/1/mois')
    expect(screen.getByRole('link', { name: 'Alliance de Lyon' })).toBeTruthy()
    // Mémorisé par un effet d'`EstablishmentScope`, après le rendu.
    await waitFor(() => expect(window.localStorage.getItem(LAST_KEY)).toBe('1'))
  })

  it('plusieurs : le dernier mémorisé', async () => {
    window.localStorage.setItem(LAST_KEY, '2')
    signedIn([LYON, NICE])
    renderWithProviders(<App />, { entry: '/' })

    expect(await screen.findByRole('heading', { level: 1, name: 'Mois de planification' })).toBeTruthy()
    expect(location()).toBe('/e/2/mois')
    expect(screen.getByRole('button', { name: 'Alliance de Nice' })).toBeTruthy()
  })

  it('plusieurs sans mémorisation : page de choix, un clic y entre et le mémorise', async () => {
    signedIn([LYON, NICE])
    renderWithProviders(<App />, { entry: '/' })

    expect(await screen.findByRole('heading', { level: 1, name: "Choix de l'établissement" })).toBeTruthy()
    expect(location()).toBe('/etablissements')
    expect(screen.queryByRole('navigation', { name: 'Navigation principale' })).toBeNull()

    await userEvent.setup().click(screen.getByRole('link', { name: 'Alliance de Nice' }))

    const heading = await screen.findByRole('heading', { level: 1, name: 'Mois de planification' })
    expect(location()).toBe('/e/2/mois')
    expect(window.localStorage.getItem(LAST_KEY)).toBe('2')
    await waitFor(() => expect(document.activeElement).toBe(heading))
  })

  it('dernier mémorisé révoqué : page de choix', async () => {
    window.localStorage.setItem(LAST_KEY, '3')
    signedIn([LYON, NICE])
    renderWithProviders(<App />, { entry: '/' })

    expect(await screen.findByRole('heading', { level: 1, name: "Choix de l'établissement" })).toBeTruthy()
    expect(location()).toBe('/etablissements')
    expect(screen.getByRole('link', { name: 'Alliance de Lyon' }).getAttribute('href')).toBe('/e/1/mois')
  })

  it('aucun établissement : message et « Se déconnecter »', async () => {
    signedIn([])
    renderWithProviders(<App />, { entry: '/' })

    expect(await screen.findByRole('heading', { level: 1, name: "Choix de l'établissement" })).toBeTruthy()
    expect(location()).toBe('/etablissements')
    expect(
      screen.getByText(
        "Aucun établissement ne vous est encore ouvert. Contactez la personne qui gère l'application.",
      ),
    ).toBeTruthy()

    await userEvent.setup().click(screen.getByRole('button', { name: 'Se déconnecter' }))

    await waitFor(() => expect(location()).toBe('/login'))
  })

  it('premier chargement par / : redirection sans déplacer le focus', async () => {
    signedIn([LYON])
    renderWithProviders(<App />, { entry: '/' })

    await screen.findByRole('heading', { level: 1, name: 'Mois de planification' })
    expect(location()).toBe('/e/1/mois')
    expect(document.activeElement).toBe(document.body)
  })

  it('rafraîchissement de la liste en échec : la page reste affichée', async () => {
    let fail = false
    mockApi({
      'GET /api/auth/session': () => json(200, SESSION),
      'GET /api/establishments': () =>
        fail ? json(500, { code: 'ERREUR_INTERNE', params: {}, details: [] }) : json(200, [LYON]),
      'GET /api/establishments/1/planning-months': () => json(200, { months: [], create_blocked: null }),
    })
    const queryClient = renderWithProviders(<App />, { entry: '/e/1/mois' })
    await screen.findByRole('heading', { level: 1, name: 'Mois de planification' })

    fail = true
    await queryClient.invalidateQueries({ queryKey: establishmentsQueryKey })

    await waitFor(() => expect(queryClient.getQueryState(establishmentsQueryKey)?.status).toBe('error'))
    expect(screen.getByRole('heading', { level: 1, name: 'Mois de planification' })).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Alliance de Lyon' })).toBeTruthy()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('liste indisponible : message, pas de redirection', async () => {
    mockApi({
      'GET /api/auth/session': () => json(200, SESSION),
      'GET /api/establishments': () => json(500, { code: 'ERREUR_INTERNE', params: {}, details: [] }),
    })
    renderWithProviders(<App />, { entry: '/' })

    expect(await screen.findByText('Établissements indisponibles. Réessayer plus tard.')).toBeTruthy()
    expect(location()).toBe('/')
  })
})

describe('isolation', () => {
  it('établissement non rattaché : page introuvable avec lien vers /', async () => {
    signedIn([LYON])
    renderWithProviders(<App />, { entry: '/e/3/mois' })

    expect(await screen.findByRole('heading', { level: 1, name: 'Page introuvable' })).toBeTruthy()
    expect(screen.queryByRole('navigation', { name: 'Navigation principale' })).toBeNull()
    expect(screen.getByRole('link', { name: 'Revenir aux mois de planification' }).getAttribute('href')).toBe('/')
    // Rien n'est mémorisé pour un établissement inaccessible.
    expect(window.localStorage.getItem(LAST_KEY)).toBeNull()
  })

  it.each(['/e/abc/mois', '/e/01/mois', '/e/1.0/mois'])('identifiant mal formé %s : page introuvable', async (entry) => {
    signedIn([LYON])
    renderWithProviders(<App />, { entry })

    expect(await screen.findByRole('heading', { level: 1, name: 'Page introuvable' })).toBeTruthy()
  })
})

describe('anciens liens', () => {
  it.each([
    ['/mois', '/e/2/mois'],
    ['/etablissement', '/e/2/etablissement'],
    ['/etablissement?onglet=a', '/e/2/etablissement?onglet=a'],
    ['/e/2', '/e/2/mois'],
  ])('%s mène à %s', async (entry, expected) => {
    window.localStorage.setItem(LAST_KEY, '2')
    signedIn([LYON, NICE])
    renderWithProviders(<App />, { entry })

    await screen.findByRole('navigation', { name: 'Navigation principale' })
    // `/e/2` passe par la coquille avant la redirection d'index vers `mois`.
    await waitFor(() => expect(location()).toBe(expected))
  })

  it('/etablissement avec plusieurs et sans mémorisation : page de choix', async () => {
    signedIn([LYON, NICE])
    renderWithProviders(<App />, { entry: '/etablissement' })

    expect(await screen.findByRole('heading', { level: 1, name: "Choix de l'établissement" })).toBeTruthy()
  })
})

describe('marque = sélecteur', () => {
  it("plusieurs : menu à choix unique, l'actif sélectionné ; un choix ouvre ses mois et le mémorise", async () => {
    signedIn([LYON, NICE])
    renderWithProviders(<App />, { entry: '/e/1/etablissement' })
    const user = userEvent.setup()

    const trigger = await screen.findByRole('button', { name: 'Alliance de Lyon' })
    expect(trigger.getAttribute('aria-haspopup')).toBe('menu')
    await user.click(trigger)

    const menu = await screen.findByRole('menu')
    const items = within(menu).getAllByRole('menuitemradio')
    expect(items.map((item) => item.textContent)).toEqual(['Alliance de Lyon', 'Alliance de Nice'])
    expect(items.map((item) => item.getAttribute('aria-checked'))).toEqual(['true', 'false'])

    await user.click(items[1])

    const heading = await screen.findByRole('heading', { level: 1, name: 'Mois de planification' })
    expect(location()).toBe('/e/2/mois')
    expect(screen.getByRole('button', { name: 'Alliance de Nice' })).toBeTruthy()
    expect(window.localStorage.getItem(LAST_KEY)).toBe('2')
    await waitFor(() => expect(document.activeElement).toBe(heading))
  })

  it('choix de la page déjà affichée : le focus revient au déclencheur', async () => {
    signedIn([LYON, NICE])
    renderWithProviders(<App />, { entry: '/e/1/mois' })
    const user = userEvent.setup()

    const trigger = await screen.findByRole('button', { name: 'Alliance de Lyon' })
    await user.click(trigger)
    const menu = await screen.findByRole('menu')
    await user.click(within(menu).getByRole('menuitemradio', { name: 'Alliance de Lyon' }))

    await waitFor(() => expect(screen.queryByRole('menu')).toBeNull())
    expect(location()).toBe('/e/1/mois')
    await waitFor(() => expect(document.activeElement).toBe(trigger))
  })

  it('Échap ferme le menu et rend le focus au déclencheur', async () => {
    signedIn([LYON, NICE])
    renderWithProviders(<App />, { entry: '/e/1/mois' })
    const user = userEvent.setup()

    const trigger = await screen.findByRole('button', { name: 'Alliance de Lyon' })
    await user.click(trigger)
    await screen.findByRole('menu')
    await user.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('menu')).toBeNull())
    expect(document.activeElement).toBe(trigger)
    expect(location()).toBe('/e/1/mois')
  })
})

describe('resolveEstablishment', () => {
  it('stockage indisponible : se rabat sur le seul établissement', () => {
    const original = Object.getOwnPropertyDescriptor(window, 'localStorage')
    Object.defineProperty(window, 'localStorage', {
      configurable: true,
      get() {
        throw new Error('bloqué')
      },
    })
    try {
      expect(resolveEstablishment([LYON])).toEqual(LYON)
      expect(resolveEstablishment([LYON, NICE])).toBeUndefined()
    } finally {
      if (original) Object.defineProperty(window, 'localStorage', original)
    }
  })
})
