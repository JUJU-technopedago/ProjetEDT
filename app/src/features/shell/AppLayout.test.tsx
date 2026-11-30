import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App from '@/App'
import { SESSION, apiError, json, mockApi, noContent, renderWithProviders } from '@/test/http'

const signedIn = () => mockApi({ 'GET /api/auth/session': () => json(200, SESSION) })

function navLink(name: string) {
  const nav = screen.getByRole('navigation', { name: 'Navigation principale' })
  const link = Array.from(nav.querySelectorAll('a')).find((a) => a.textContent === name)
  if (!link) throw new Error(`lien absent : ${name}`)
  return link
}

describe('coquille', () => {
  it('accueil : / redirige vers /mois, entrée « Mois de planification » active', async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/' })

    expect(await screen.findByRole('heading', { level: 1, name: 'Mois de planification' })).toBeTruthy()
    expect(screen.getByTestId('location').textContent).toBe('/mois')
    expect(screen.getByText('Aucun mois de planification.')).toBeTruthy()
    expect(navLink('Mois de planification').getAttribute('aria-current')).toBe('page')
    expect(navLink('Établissement').getAttribute('aria-current')).toBeNull()
    expect(screen.getByText('Connecté en tant que julien')).toBeTruthy()
    // L'indicateur d'état du serveur a disparu de l'interface.
    expect(screen.queryByText(/Serveur disponible|État du serveur/)).toBeNull()
  })

  it('navigation : clic sur « Établissement », aria-current déplacé', async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/mois' })
    await screen.findByRole('heading', { level: 1, name: 'Mois de planification' })

    await userEvent.setup().click(navLink('Établissement'))

    expect(await screen.findByRole('heading', { level: 1, name: 'Établissement' })).toBeTruthy()
    expect(screen.getByTestId('location').textContent).toBe('/etablissement')
    expect(screen.getByText("L'établissement n'est pas encore configuré.")).toBeTruthy()
    expect(navLink('Établissement').getAttribute('aria-current')).toBe('page')
    expect(navLink('Mois de planification').getAttribute('aria-current')).toBeNull()
    expect(document.title).toBe('Établissement · Emploi du temps')
  })

  it('marque provisoire : « Établissement non configuré », lien vers /etablissement', async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/mois' })

    const brand = await screen.findByRole('link', { name: 'Établissement non configuré' })
    expect(brand.getAttribute('href')).toBe('/etablissement')
  })

  it('non connecté : /login?next=/etablissement, puis retour sur /etablissement', async () => {
    let signedInNow = false
    mockApi({
      'GET /api/auth/session': () =>
        signedInNow ? json(200, SESSION) : apiError(401, 'NON_AUTHENTIFIE')(),
      'POST /api/auth/login': () => {
        signedInNow = true
        return noContent()
      },
    })
    renderWithProviders(<App />, { entry: '/etablissement' })

    await screen.findByRole('button', { name: 'Se connecter' })
    expect(screen.getByTestId('location').textContent).toBe(
      `/login?next=${encodeURIComponent('/etablissement')}`,
    )

    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Identifiant'), 'julien')
    await user.type(screen.getByLabelText('Mot de passe'), 'cheval-agrafe-correct-batterie')
    await user.click(screen.getByRole('button', { name: 'Se connecter' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Établissement' })).toBeTruthy()
    expect(screen.getByTestId('location').textContent).toBe('/etablissement')
  })

  it('route inconnue : page « introuvable » dans la coquille, lien vers /mois', async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/xyz' })

    expect(await screen.findByRole('heading', { level: 1, name: 'Page introuvable' })).toBeTruthy()
    expect(screen.getByRole('navigation', { name: 'Navigation principale' })).toBeTruthy()
    const back = screen.getByRole('link', { name: 'Revenir aux mois de planification' })
    expect(back.getAttribute('href')).toBe('/mois')
  })

  it('/mois/xyz : page introuvable, aucune entrée marquée aria-current', async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/mois/xyz' })

    expect(await screen.findByRole('heading', { level: 1, name: 'Page introuvable' })).toBeTruthy()
    const nav = screen.getByRole('navigation', { name: 'Navigation principale' })
    expect(nav.querySelectorAll('[aria-current]')).toHaveLength(0)
  })

  it("clavier : ordre de tabulation = ordre de lecture, lien d'évitement en premier", async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/xyz' })
    await screen.findByRole('heading', { level: 1, name: 'Page introuvable' })
    const user = userEvent.setup()

    const order: (string | null)[] = []
    for (let i = 0; i < 6; i++) {
      await user.tab()
      order.push(document.activeElement?.textContent ?? null)
    }

    expect(order).toEqual([
      'Aller au contenu',
      'Établissement non configuré',
      'Mois de planification',
      'Établissement',
      'Se déconnecter',
      'Revenir aux mois de planification',
    ])
  })

  it("lien d'évitement : envoie le focus sur le contenu principal", async () => {
    signedIn()
    renderWithProviders(<App />, { entry: '/mois' })
    await screen.findByRole('heading', { level: 1, name: 'Mois de planification' })
    const user = userEvent.setup()

    await user.tab()
    await user.keyboard('{Enter}')

    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('main')))
  })
})
