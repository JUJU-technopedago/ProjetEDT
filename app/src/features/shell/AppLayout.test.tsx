import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App from '@/App'
import { LYON, SESSION, apiError, json, mockApi, noContent, renderWithProviders } from '@/test/http'

const signedIn = (establishments = [LYON]) =>
  mockApi({
    'GET /api/auth/session': () => json(200, SESSION),
    'GET /api/establishments': () => json(200, establishments),
    'GET /api/establishments/1/planning-months': () => json(200, { months: [], create_blocked: null }),
  })

function navLink(name: string) {
  const nav = screen.getByRole('navigation', { name: 'Navigation principale' })
  const link = Array.from(nav.querySelectorAll('a')).find((a) => a.textContent === name)
  if (!link) throw new Error(`lien absent : ${name}`)
  return link
}

describe('coquille', () => {
  it('accueil : / mène à /e/1/mois, entrée « Mois de planification » active', async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/' })

    expect(await screen.findByRole('heading', { level: 1, name: 'Mois de planification' })).toBeTruthy()
    expect(screen.getByTestId('location').textContent).toBe('/e/1/mois')
    expect(await screen.findByText('Aucun mois de planification.')).toBeTruthy()
    expect(navLink('Mois de planification').getAttribute('aria-current')).toBe('page')
    expect(navLink('Mois de planification').getAttribute('href')).toBe('/e/1/mois')
    expect(navLink('Établissement').getAttribute('aria-current')).toBeNull()
    expect(screen.getByText('Connecté en tant que julien')).toBeTruthy()
    // L'indicateur d'état du serveur a disparu de l'interface.
    expect(screen.queryByText(/Serveur disponible|État du serveur/)).toBeNull()
  })

  it('navigation : clic sur « Établissement », aria-current déplacé, focus sur le <h1>', async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/e/1/mois' })
    await screen.findByRole('heading', { level: 1, name: 'Mois de planification' })

    await userEvent.setup().click(navLink('Établissement'))

    const heading = await screen.findByRole('heading', { level: 1, name: 'Établissement' })
    expect(screen.getByTestId('location').textContent).toBe('/e/1/etablissement')
    expect(screen.getByRole('tab', { name: /^Réglages/ }).getAttribute('aria-selected')).toBe('true')
    expect(navLink('Établissement').getAttribute('aria-current')).toBe('page')
    expect(navLink('Mois de planification').getAttribute('aria-current')).toBeNull()
    expect(document.title).toBe('Établissement · Emploi du temps')
    await waitFor(() => expect(document.activeElement).toBe(heading))
  })

  it('premier chargement : le focus reste en haut de page', async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/e/1/mois' })
    await screen.findByRole('heading', { level: 1, name: 'Mois de planification' })

    expect(document.activeElement).toBe(document.body)
  })

  it('un seul établissement : la marque porte son nom, lien vers sa page Établissement', async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/e/1/mois' })

    const brand = await screen.findByRole('link', { name: 'Alliance de Lyon' })
    expect(brand.getAttribute('href')).toBe('/e/1/etablissement')
    expect(screen.queryByRole('button', { name: 'Alliance de Lyon' })).toBeNull()
    expect(screen.queryByText('Établissement non configuré')).toBeNull()
  })

  it('non connecté : /login?next=/e/1/etablissement, puis retour sur /e/1/etablissement', async () => {
    let signedInNow = false
    mockApi({
      'GET /api/auth/session': () =>
        signedInNow ? json(200, SESSION) : apiError(401, 'NON_AUTHENTIFIE')(),
      'POST /api/auth/login': () => {
        signedInNow = true
        return noContent()
      },
      'GET /api/establishments': () => json(200, [LYON]),
    })
    renderWithProviders(<App />, { entry: '/e/1/etablissement' })

    await screen.findByRole('button', { name: 'Se connecter' })
    expect(screen.getByTestId('location').textContent).toBe(
      `/login?next=${encodeURIComponent('/e/1/etablissement')}`,
    )

    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Identifiant'), 'julien')
    await user.type(screen.getByLabelText('Mot de passe'), 'cheval-agrafe-correct-batterie')
    await user.click(screen.getByRole('button', { name: 'Se connecter' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Établissement' })).toBeTruthy()
    expect(screen.getByTestId('location').textContent).toBe('/e/1/etablissement')
  })

  it("section inconnue : page « introuvable » dans la coquille, lien vers les mois de l'établissement", async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/e/1/xyz' })

    expect(await screen.findByRole('heading', { level: 1, name: 'Page introuvable' })).toBeTruthy()
    expect(screen.getByRole('navigation', { name: 'Navigation principale' })).toBeTruthy()
    const back = screen.getByRole('link', { name: 'Revenir aux mois de planification' })
    expect(back.getAttribute('href')).toBe('/e/1/mois')
  })

  it('/e/1/mois/xyz : page introuvable, aucune entrée marquée aria-current', async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/e/1/mois/xyz' })

    expect(await screen.findByRole('heading', { level: 1, name: 'Page introuvable' })).toBeTruthy()
    const nav = screen.getByRole('navigation', { name: 'Navigation principale' })
    expect(nav.querySelectorAll('[aria-current]')).toHaveLength(0)
  })

  it('route inconnue hors établissement : page introuvable, lien vers /', async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/xyz' })

    expect(await screen.findByRole('heading', { level: 1, name: 'Page introuvable' })).toBeTruthy()
    expect(screen.queryByRole('navigation', { name: 'Navigation principale' })).toBeNull()
    const back = screen.getByRole('link', { name: 'Revenir aux mois de planification' })
    expect(back.getAttribute('href')).toBe('/')
  })

  it("clavier : ordre de tabulation = ordre de lecture, lien d'évitement en premier", async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/e/1/xyz' })
    await screen.findByRole('heading', { level: 1, name: 'Page introuvable' })
    const user = userEvent.setup()

    const order: (string | null)[] = []
    for (let i = 0; i < 6; i++) {
      await user.tab()
      order.push(document.activeElement?.textContent ?? null)
    }

    expect(order).toEqual([
      'Aller au contenu',
      'Alliance de Lyon',
      'Mois de planification',
      'Établissement',
      'Se déconnecter',
      'Revenir aux mois de planification',
    ])
  })

  it("lien d'évitement : envoie le focus sur le contenu principal", async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/e/1/mois' })
    await screen.findByRole('heading', { level: 1, name: 'Mois de planification' })
    const user = userEvent.setup()

    await user.tab()
    await user.keyboard('{Enter}')

    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('main')))
  })
})
