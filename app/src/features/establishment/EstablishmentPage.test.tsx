import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import App from '@/App'
import { toast } from 'sonner'
import { Toaster } from '@/components/ui/sonner'
import { logoMediaType } from './establishment-api'
import { LYON, NICE, SESSION, apiError, json, mockApi, noContent, renderWithProviders } from '@/test/http'

type Settings = {
  name: string
  country_code: string | null
  holiday_zone: string | null
  overtime_threshold_pct: number
  time_step_minutes: number
  date_input_format: string
  has_logo: boolean
}

const COUNTRIES = [
  { code: 'AE', holiday_zones: [], regions: [] },
  {
    code: 'DE',
    holiday_zones: [],
    regions: [
      { code: 'BE', name: 'Berlin' },
      { code: 'BY', name: 'Bayern' },
    ],
  },
  { code: 'FR', holiday_zones: ['metropole', 'alsace-moselle'], regions: [] },
]

const TABS = ['types-de-cours', 'salles', 'professeurs', 'jours-feries']

beforeAll(() => {
  // jsdom n'implémente ni ResizeObserver (Popover) ni scrollIntoView (cmdk).
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver
  Element.prototype.scrollIntoView ??= () => {}
})

/** Serveur simulé : établissement 1 (« Alliance de Lyon »), non réglé au départ. */
function fakeServer({ configured = false, logo = false, others = [] as (typeof NICE)[] } = {}) {
  const state = {
    settings: {
      name: 'Alliance de Lyon',
      country_code: configured ? 'FR' : null,
      holiday_zone: configured ? 'metropole' : null,
      overtime_threshold_pct: 0,
      time_step_minutes: 30,
      date_input_format: 'DD/MM/YYYY',
      has_logo: logo,
    } as Settings,
    logoVersion: logo ? 'v1' : null,
    revoked: false,
    /** Refus (422 par défaut) renvoyé au prochain enregistrement, puis oublié. */
    refuse: null as { code: string; params?: Record<string, unknown>; status?: number } | null,
    puts: [] as unknown[],
    uploads: [] as { type: string | null; size: number }[],
    rooms: [] as { id: number; name: string }[],
    courseTypes: [] as unknown[],
    teachers: [] as unknown[],
    /** Années de jours fériés déjà ouvertes (chargées par le serveur). */
    holidayYears: [] as number[],
    /** État imposé de certains onglets (par nom). */
    tabOverrides: {} as Record<string, unknown>,
  }
  const lyon = () => ({
    ...LYON,
    name: state.settings.name,
    configured: state.settings.country_code !== null,
    logo_version: state.logoVersion,
  })
  const gone = apiError(404, 'ETABLISSEMENT_INTROUVABLE')
  const fetchMock = mockApi({
    'GET /api/auth/session': () => json(200, SESSION),
    'GET /api/establishments': () => json(200, state.revoked ? others : [lyon(), ...others]),
    'GET /api/countries': () => json(200, COUNTRIES),
    'GET /api/establishments/1/rooms': () => json(200, state.rooms),
    'GET /api/establishments/1/course-types': () => json(200, state.courseTypes),
    'GET /api/establishments/1/teachers': () => json(200, state.teachers),
    // Première ouverture d'une année : chargée, l'onglet passe à « terminé ».
    'GET /api/establishments/1/holidays': (request) => {
      const year = Number(new URL(request.url).searchParams.get('year'))
      state.holidayYears.push(year)
      state.tabOverrides['jours-feries'] = {
        tab: 'jours-feries',
        state: 'done',
        summary: { code: 'ONGLET_JOURS_FERIES_FAIT', params: { count: 1, year } },
      }
      return json(200, {
        year,
        country_code: 'FR',
        holiday_zone: 'metropole',
        load: { source: 'calendrier.api.gouv.fr', official: true, consulted_at: '2026-11-29T10:00:00Z', failed_source: null },
        holidays: [
          { date: `${year}-07-14`, name: '14 juillet', origin: 'source', key: `${year}-07-14`, corrected: false, to_confirm: false, kind: 'holiday' },
        ],
        deleted: [],
        reminders: [],
      })
    },
    'GET /api/establishments/1/settings': () => (state.revoked ? gone() : json(200, state.settings)),
    'GET /api/establishments/1/tabs': () =>
      state.revoked
        ? gone()
        : json(200, [
            state.settings.country_code
              ? {
                  tab: 'reglages',
                  state: 'done',
                  summary: {
                    code: 'ONGLET_REGLAGES_FAIT',
                    params: { name: state.settings.name, country_code: state.settings.country_code },
                  },
                }
              : { tab: 'reglages', state: 'todo', summary: { code: 'ONGLET_A_FAIRE', params: {} } },
            ...TABS.map(
              (tab) => state.tabOverrides[tab] ?? { tab, state: 'todo', summary: { code: 'ONGLET_A_FAIRE', params: {} } },
            ),
          ]),
    'PUT /api/establishments/1/logo': (request) => {
      state.uploads.push({ type: request.headers.get('content-type'), size: 0 })
      state.logoVersion = `v${state.uploads.length + 1}`
      state.settings = { ...state.settings, has_logo: true }
      return noContent()
    },
    'DELETE /api/establishments/1/logo': () => {
      state.logoVersion = null
      state.settings = { ...state.settings, has_logo: false }
      return noContent()
    },
    'POST /api/auth/logout': noContent,
  })

  // PUT des réglages : la réponse dépend du corps, lu de façon asynchrone.
  const base = fetchMock.getMockImplementation()!
  fetchMock.mockImplementation(async (input, init) => {
    const request = input as Request
    if (request.method === 'PUT' && new URL(request.url).pathname === '/api/establishments/1/settings') {
      if (state.revoked) return gone()
      const body = (await request.json()) as Settings
      state.puts.push(body)
      if (state.refuse) {
        const { code, params = {}, status = 422 } = state.refuse
        state.refuse = null
        return json(status, { code, params, details: [] })
      }
      if (typeof body.overtime_threshold_pct !== 'number' || body.overtime_threshold_pct > 100) {
        return json(422, { code: 'SEUIL_HORS_BORNES', params: { min_pct: 0, max_pct: 100 }, details: [] })
      }
      state.settings = { ...body, has_logo: state.settings.has_logo }
      return json(200, state.settings)
    }
    return base(input, init)
  })
  return state
}

const location = () => screen.getByTestId('location').textContent

function renderApp(entry: string) {
  return renderWithProviders(
    <>
      <App />
      <Toaster />
    </>,
    { entry },
  )
}

describe('entrée dans un établissement non réglé', () => {
  it('/ mène à Réglages, onglet « à faire », marque au nom', async () => {
    fakeServer()
    renderApp('/')

    expect(await screen.findByRole('heading', { level: 1, name: 'Établissement' })).toBeTruthy()
    expect(location()).toBe('/e/1/etablissement?onglet=reglages')
    const reglages = await screen.findByRole('tab', { name: 'Réglages, à faire' })
    expect(reglages.getAttribute('aria-selected')).toBe('true')
    expect(screen.getByRole('link', { name: 'Alliance de Lyon' })).toBeTruthy()
  })

  it('page de choix : un établissement non réglé mène à ses Réglages', async () => {
    fakeServer({ others: [NICE] })
    renderApp('/etablissements')

    const link = await screen.findByRole('link', { name: 'Alliance de Lyon' })
    expect(link.getAttribute('href')).toBe('/e/1/etablissement?onglet=reglages')
    expect(screen.getByRole('link', { name: 'Alliance de Nice' }).getAttribute('href')).toBe('/e/2/mois')
  })

  it('menu de la marque : choisir un établissement non réglé ouvre ses Réglages', async () => {
    fakeServer({ others: [NICE] })
    renderApp('/e/2/mois')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Alliance de Nice' }))
    await user.click(within(await screen.findByRole('menu')).getByRole('menuitemradio', { name: 'Alliance de Lyon' }))

    await waitFor(() => expect(location()).toBe('/e/1/etablissement?onglet=reglages'))
  })

  it('établissement réglé : / mène à ses mois', async () => {
    fakeServer({ configured: true })
    renderApp('/')

    await screen.findByRole('heading', { level: 1, name: 'Mois de planification' })
    expect(location()).toBe('/e/1/mois')
  })
})

describe('onglets', () => {
  it('cinq onglets ; ?onglet=salles ouvre Salles, « à faire »', async () => {
    fakeServer({ configured: true })
    renderApp('/e/1/etablissement?onglet=salles')

    const salles = await screen.findByRole('tab', { name: 'Salles, à faire' })
    expect(salles.getAttribute('aria-selected')).toBe('true')
    expect(screen.getAllByRole('tab').map((tab) => tab.getAttribute('aria-label')?.split(',')[0])).toEqual([
      'Réglages',
      'Types de cours',
      'Salles',
      'Professeurs',
      'Jours fériés',
    ])
    expect(await screen.findByText('Aucune salle.')).toBeTruthy()
    expect(await screen.findByRole('tab', { name: 'Réglages, terminé, Alliance de Lyon · France' })).toBeTruthy()
  })

  it('salles enregistrées : onglet « terminé » avec leur nombre, tableau des salles', async () => {
    const server = fakeServer({ configured: true })
    server.tabOverrides = {
      salles: { tab: 'salles', state: 'done', summary: { code: 'ONGLET_SALLES_FAIT', params: { count: 3 } } },
    }
    server.rooms = [
      { id: 1, name: 'Salle 1' },
      { id: 2, name: 'Salle 2' },
      { id: 3, name: 'Salle 10' },
    ]
    renderApp('/e/1/etablissement?onglet=salles')

    expect(await screen.findByRole('tab', { name: 'Salles, terminé, 3 salles' })).toBeTruthy()
    expect(await screen.findByRole('textbox', { name: 'Nom, Salle 10' })).toBeTruthy()
  })

  it("?onglet=jours-feries : l'année en cours se charge seule, l'onglet passe à « terminé »", async () => {
    const server = fakeServer({ configured: true })
    renderApp('/e/1/etablissement?onglet=jours-feries')
    const year = new Date().getFullYear()

    expect(await screen.findByText('Source : calendrier.api.gouv.fr, consulté le 29 novembre 2026')).toBeTruthy()
    expect(server.holidayYears).toEqual([year])
    const tab = await screen.findByRole('tab', { name: `Jours fériés, terminé, 1 jour férié en ${year}` })
    expect(tab.getAttribute('aria-selected')).toBe('true')
  })

  it('Jours fériés : le résumé compte séparément les jours travaillés exceptionnels', async () => {
    const server = fakeServer({ configured: true })
    server.tabOverrides['jours-feries'] = {
      tab: 'jours-feries',
      state: 'done',
      summary: { code: 'ONGLET_JOURS_FERIES_ET_TRAVAILLES_FAIT', params: { count: 11, workdays: 6, year: 2026 } },
    }
    renderApp('/e/1/etablissement?onglet=salles')

    expect(
      await screen.findByRole('tab', { name: 'Jours fériés, terminé, 11 jours fériés et 6 jours travaillés en 2026' }),
    ).toBeTruthy()
  })

  it('changer de zone dans Réglages : Jours fériés relit la liste', async () => {
    const server = fakeServer({ configured: true })
    renderApp('/e/1/etablissement?onglet=jours-feries')
    const user = userEvent.setup()
    await screen.findByText('Source : calendrier.api.gouv.fr, consulté le 29 novembre 2026')
    expect(server.holidayYears).toHaveLength(1)

    await user.click(screen.getByRole('tab', { name: /^Réglages/ }))
    await user.click(await screen.findByRole('combobox', { name: 'Zone des jours fériés' }))
    await user.click(await screen.findByRole('option', { name: 'Alsace-Moselle' }))
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))
    await screen.findByText('Réglages enregistrés.')
    expect(server.puts[0]).toMatchObject({ country_code: 'FR', holiday_zone: 'alsace-moselle' })

    await user.click(screen.getByRole('tab', { name: /^Jours fériés/ }))

    await waitFor(() => expect(server.holidayYears).toHaveLength(2))
    expect(await screen.findByText('14 juillet')).toBeTruthy()
    // Le Toast ne doit pas survivre au test suivant (file de sonner globale).
    toast.dismiss()
    await waitFor(() => expect(screen.queryByText('Réglages enregistrés.')).toBeNull())
  })

  it('?onglet=types-de-cours ouvre Types de cours : état vide, « à faire »', async () => {
    fakeServer({ configured: true })
    renderApp('/e/1/etablissement?onglet=types-de-cours')

    expect(await screen.findByText('Aucun type de cours.')).toBeTruthy()
    const tab = await screen.findByRole('tab', { name: 'Types de cours, à faire' })
    expect(tab.getAttribute('aria-selected')).toBe('true')
  })

  it('types de cours enregistrés : onglet « terminé » avec leur nombre, tableau', async () => {
    const server = fakeServer({ configured: true })
    server.tabOverrides = {
      'types-de-cours': {
        tab: 'types-de-cours',
        state: 'done',
        summary: { code: 'ONGLET_TYPES_COURS_FAIT', params: { count: 2 } },
      },
    }
    const coherence = { code: 'COHERENCE_OK', params: { planned_minutes: 3600 } }
    const schedule = { weekdays: [1, 2, 3, 4, 5], start_minute: 540, end_minute: 720, session_weeks: 4 }
    server.courseTypes = [
      { id: 1, name: 'Intensif matin', ...schedule, planned_minutes: 3600, coherence },
      { id: 2, name: 'Intensif soir', ...schedule, planned_minutes: 3600, coherence },
    ]
    renderApp('/e/1/etablissement?onglet=types-de-cours')

    expect(await screen.findByRole('tab', { name: 'Types de cours, terminé, 2 types de cours' })).toBeTruthy()
    expect(await screen.findByRole('textbox', { name: 'Nom, Intensif soir' })).toBeTruthy()
  })

  it('professeurs actifs : onglet « terminé » avec leur nombre, tableau avec #id', async () => {
    const server = fakeServer({ configured: true })
    server.tabOverrides = {
      professeurs: {
        tab: 'professeurs',
        state: 'done',
        summary: { code: 'ONGLET_PROFESSEURS_FAIT', params: { count: 1 } },
      },
    }
    server.teachers = [
      {
        id: 57,
        first_name: 'Sophie',
        last_name: 'MARTIN',
        allowed_levels: ['A1', 'A2', 'B1'],
        preferred_levels: ['B1'],
        planned_minutes: 1920,
        archived: false,
        display_name: 'Sophie M.',
        weekly_unavailability: [],
      },
    ]
    renderApp('/e/1/etablissement?onglet=professeurs')

    expect(await screen.findByRole('tab', { name: 'Professeurs, terminé, 1 professeur' })).toBeTruthy()
    expect(await screen.findByRole('textbox', { name: 'NOM, Sophie MARTIN #57' })).toBeTruthy()
    expect(screen.getByText('#57')).toBeTruthy()
  })

  it('?onglet inconnu : Réglages', async () => {
    fakeServer()
    renderApp('/e/1/etablissement?onglet=x')

    const reglages = await screen.findByRole('tab', { name: /^Réglages/ })
    expect(reglages.getAttribute('aria-selected')).toBe('true')
  })

  it("changer d'onglet : l'URL suit, le focus reste sur l'onglet", async () => {
    fakeServer()
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const professeurs = await screen.findByRole('tab', { name: /^Professeurs/ })
    await user.click(professeurs)

    await waitFor(() => expect(location()).toBe('/e/1/etablissement?onglet=professeurs'))
    expect(document.activeElement).toBe(professeurs)
    expect(await screen.findByText('Aucun professeur.')).toBeTruthy()
  })
})

describe('formulaire Réglages', () => {
  it('enregistrer : Toast, onglet terminé, marque renommée, / mène aux mois', async () => {
    const server = fakeServer()
    renderApp('/e/1/etablissement?onglet=reglages')
    const user = userEvent.setup()

    const save = await screen.findByRole('button', { name: 'Enregistrer' })
    expect(save.hasAttribute('disabled')).toBe(true)

    const name = screen.getByLabelText("Nom de l'établissement")
    await user.clear(name)
    await user.type(name, 'Alliance française de Lyon')
    await user.click(screen.getByRole('combobox', { name: 'Pays' }))
    await user.click(await screen.findByRole('option', { name: 'France' }))
    await user.click(screen.getByRole('combobox', { name: 'Zone des jours fériés' }))
    await user.click(await screen.findByRole('option', { name: 'Métropole' }))
    const threshold = screen.getByLabelText('Seuil de dépassement (%)')
    await user.clear(threshold)
    await user.type(threshold, '10')
    expect(save.hasAttribute('disabled')).toBe(false)
    await user.click(save)

    expect(await screen.findByText('Réglages enregistrés.')).toBeTruthy()
    expect(server.puts).toEqual([
      {
        name: 'Alliance française de Lyon',
        country_code: 'FR',
        holiday_zone: 'metropole',
        overtime_threshold_pct: 10,
        time_step_minutes: 30,
        date_input_format: 'DD/MM/YYYY',
      },
    ])
    expect(
      await screen.findByRole('tab', { name: 'Réglages, terminé, Alliance française de Lyon · France' }),
    ).toBeTruthy()
    expect(await screen.findByRole('link', { name: 'Alliance française de Lyon' })).toBeTruthy()
    await waitFor(() => expect(save.hasAttribute('disabled')).toBe(true))
  })

  it('pays hors France : pas de zone, envoyée nulle', async () => {
    const server = fakeServer({ configured: true })
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('combobox', { name: 'Pays' }))
    await user.click(await screen.findByRole('option', { name: 'Allemagne' }))
    expect(screen.queryByRole('combobox', { name: 'Zone des jours fériés' })).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))

    await waitFor(() => expect(server.puts).toHaveLength(1))
    expect(server.puts[0]).toMatchObject({ country_code: 'DE', holiday_zone: null })
  })

  it('pays avec régions : liste « Région », « Aucune région » par défaut, région envoyée', async () => {
    const server = fakeServer({ configured: true })
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('combobox', { name: 'Pays' }))
    await user.click(await screen.findByRole('option', { name: 'Allemagne' }))
    const region = screen.getByRole('combobox', { name: 'Région' })
    expect(region.textContent).toBe('Aucune région')
    await user.click(region)
    const options = within(await screen.findByRole('listbox')).getAllByRole('option')
    expect(options.map((option) => option.textContent)).toEqual(['Aucune région', 'Bayern', 'Berlin'])
    await user.click(screen.getByRole('option', { name: 'Bayern' }))
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))

    await waitFor(() => expect(server.puts).toHaveLength(1))
    expect(server.puts[0]).toMatchObject({ country_code: 'DE', holiday_zone: 'BY' })
  })

  it('« Aucune région » : envoyée nulle', async () => {
    const server = fakeServer({ configured: true })
    server.settings = { ...server.settings, country_code: 'DE', holiday_zone: 'BY' }
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const region = await screen.findByRole('combobox', { name: 'Région' })
    expect(region.textContent).toBe('Bayern')
    await user.click(region)
    await user.click(await screen.findByRole('option', { name: 'Aucune région' }))
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))

    await waitFor(() => expect(server.puts).toHaveLength(1))
    expect(server.puts[0]).toMatchObject({ country_code: 'DE', holiday_zone: null })
  })

  it('pays sans région : pas de liste « Région » ; changer de pays remet la région à vide', async () => {
    const server = fakeServer({ configured: true })
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()
    const choose = async (country: string) => {
      await user.click(screen.getByRole('combobox', { name: 'Pays' }))
      await user.click(await screen.findByRole('option', { name: country }))
    }

    await screen.findByRole('combobox', { name: 'Zone des jours fériés' })
    await choose('Allemagne')
    await user.click(screen.getByRole('combobox', { name: 'Région' }))
    await user.click(await screen.findByRole('option', { name: 'Bayern' }))
    await choose('Émirats arabes unis')
    expect(screen.queryByRole('combobox', { name: 'Région' })).toBeNull()
    expect(screen.queryByRole('combobox', { name: 'Zone des jours fériés' })).toBeNull()

    await choose('Allemagne')
    expect(screen.getByRole('combobox', { name: 'Région' }).textContent).toBe('Aucune région')
    await choose('Émirats arabes unis')
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))
    await waitFor(() => expect(server.puts).toHaveLength(1))
    expect(server.puts[0]).toMatchObject({ country_code: 'AE', holiday_zone: null })
  })

  it('retour au pays enregistré : sa région revient, rien à enregistrer', async () => {
    const server = fakeServer({ configured: true })
    server.settings = { ...server.settings, country_code: 'DE', holiday_zone: 'BY' }
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    await screen.findByRole('combobox', { name: 'Région' })
    await user.click(screen.getByRole('combobox', { name: 'Pays' }))
    await user.click(await screen.findByRole('option', { name: 'Émirats arabes unis' }))
    await user.click(screen.getByRole('combobox', { name: 'Pays' }))
    await user.click(await screen.findByRole('option', { name: 'Allemagne' }))

    expect(screen.getByRole('combobox', { name: 'Région' }).textContent).toBe('Bayern')
    expect(screen.getByRole('button', { name: 'Enregistrer' }).hasAttribute('disabled')).toBe(true)
  })

  it('ZONE_INVALIDE pour une région : message sous le champ Région', async () => {
    const server = fakeServer({ configured: true })
    server.settings = { ...server.settings, country_code: 'DE', holiday_zone: 'BY' }
    server.refuse = { code: 'ZONE_INVALIDE' }
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const name = await screen.findByLabelText("Nom de l'établissement")
    await user.type(name, ' 2')
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))

    const error = await screen.findByText('Zone ou région inconnue : choisir une zone pour la France, ou une région du pays.')
    const region = screen.getByRole('combobox', { name: 'Région' })
    expect(region.getAttribute('aria-invalid')).toBe('true')
    expect(region.getAttribute('aria-describedby')?.split(' ')).toContain(error.id)
  })

  it('refus du serveur : erreur sous le champ, saisie conservée', async () => {
    fakeServer({ configured: true })
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const threshold = await screen.findByLabelText('Seuil de dépassement (%)')
    await user.clear(threshold)
    await user.type(threshold, '101')
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))

    const message = 'Le seuil doit être un nombre entier entre 0 et 100 %.'
    expect(await screen.findByText(message)).toBeTruthy()
    expect(threshold.getAttribute('aria-invalid')).toBe('true')
    expect(threshold.getAttribute('aria-describedby')).toContain(screen.getByText(message).id)
    expect((threshold as HTMLInputElement).value).toBe('101')
    // Toujours modifié : « Enregistrer » reste actif.
    expect(screen.getByRole('button', { name: 'Enregistrer' }).hasAttribute('disabled')).toBe(false)
  })
})

describe('formulaire Réglages : pas de saisie des horaires', () => {
  it('deux options, 30 min par défaut ; passer à 1 h est envoyé', async () => {
    const server = fakeServer({ configured: true })
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const group = await screen.findByRole('group', { name: 'Pas de saisie des horaires' })
    const half = within(group).getByRole('radio', { name: '30 min' }) as HTMLInputElement
    const hour = within(group).getByRole('radio', { name: '1 h' }) as HTMLInputElement
    expect(half.checked).toBe(true)
    expect(hour.checked).toBe(false)
    expect(screen.getByRole('button', { name: 'Enregistrer' }).hasAttribute('disabled')).toBe(true)

    await user.click(hour)
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))

    await waitFor(() => expect(server.puts).toEqual([expect.objectContaining({ time_step_minutes: 60 })]))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Enregistrer' }).hasAttribute('disabled')).toBe(true))
    expect(hour.checked).toBe(true)
  })

  it('409 PAS_HORAIRE_INCOMPATIBLE : message sous le champ avec le nombre de professeurs, saisie gardée', async () => {
    const server = fakeServer({ configured: true })
    server.refuse = { code: 'PAS_HORAIRE_INCOMPATIBLE', params: { count: 2 }, status: 409 }
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const group = await screen.findByRole('group', { name: 'Pas de saisie des horaires' })
    const hour = within(group).getByRole('radio', { name: '1 h' }) as HTMLInputElement
    await user.click(hour)
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))

    const message =
      "Passage à 1 h impossible : 2 professeurs ont une indisponibilité ou une absence à la demi-heure (archivés compris). Corriger d'abord leurs grilles ou leurs absences."
    const error = await screen.findByText(message)
    expect(group.getAttribute('aria-describedby')?.split(' ')).toContain(error.id)
    expect(within(group).getByText(message)).toBeTruthy()
    expect(hour.getAttribute('aria-invalid')).toBe('true')
    expect(hour.checked).toBe(true)
    expect(screen.getByRole('button', { name: 'Enregistrer' }).hasAttribute('disabled')).toBe(false)
  })
})

describe('formulaire Réglages : format de saisie des dates', () => {
  it('deux options, JJ/MM/AAAA par défaut ; passer à AAAA/MM/JJ est envoyé', async () => {
    const server = fakeServer({ configured: true })
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const group = await screen.findByRole('group', { name: 'Format de saisie des dates' })
    const dmy = within(group).getByRole('radio', { name: 'JJ/MM/AAAA' }) as HTMLInputElement
    const ymd = within(group).getByRole('radio', { name: 'AAAA/MM/JJ' }) as HTMLInputElement
    expect(dmy.checked).toBe(true)
    expect(ymd.checked).toBe(false)
    expect(screen.getByRole('button', { name: 'Enregistrer' }).hasAttribute('disabled')).toBe(true)

    await user.click(ymd)
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))

    await waitFor(() =>
      expect(server.puts).toEqual([expect.objectContaining({ date_input_format: 'YYYY/MM/DD', time_step_minutes: 30 })]),
    )
    await waitFor(() => expect(screen.getByRole('button', { name: 'Enregistrer' }).hasAttribute('disabled')).toBe(true))
    expect(ymd.checked).toBe(true)
  })

  it('422 FORMAT_DATE_INVALIDE : message sous le champ', async () => {
    const server = fakeServer({ configured: true })
    server.refuse = { code: 'FORMAT_DATE_INVALIDE', params: { field: 'date_input_format' } }
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const group = await screen.findByRole('group', { name: 'Format de saisie des dates' })
    await user.click(within(group).getByRole('radio', { name: 'AAAA/MM/JJ' }))
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))

    const error = await within(group).findByText('Choisir le format JJ/MM/AAAA ou AAAA/MM/JJ.')
    expect(group.getAttribute('aria-describedby')?.split(' ')).toContain(error.id)
  })
})

describe('formulaire Réglages : refus et resynchronisation', () => {
  it('ZONE_INVALIDE : message sous la zone, combobox invalide et décrite par le message', async () => {
    const server = fakeServer({ configured: true })
    server.refuse = { code: 'ZONE_INVALIDE' }
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const name = await screen.findByLabelText("Nom de l'établissement")
    await user.type(name, ' 2')
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))

    const message = 'Zone ou région inconnue : choisir une zone pour la France, ou une région du pays.'
    const error = await screen.findByText(message)
    const zone = screen.getByRole('combobox', { name: 'Zone des jours fériés' })
    expect(zone.getAttribute('aria-invalid')).toBe('true')
    expect(zone.getAttribute('aria-describedby')?.split(' ')).toContain(error.id)
    expect(name.getAttribute('aria-invalid')).toBeNull()
  })

  it('NOM_ETABLISSEMENT_INVALIDE : message sous le nom ; corriger la saisie efface le refus', async () => {
    const server = fakeServer({ configured: true })
    server.refuse = { code: 'NOM_ETABLISSEMENT_INVALIDE', params: { max_length: 80 } }
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const name = await screen.findByLabelText("Nom de l'établissement")
    await user.clear(name)
    await user.type(name, ' ')
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))

    const message = 'Le nom doit compter entre 1 et 80 caractères.'
    const error = await screen.findByText(message)
    expect(name.getAttribute('aria-invalid')).toBe('true')
    expect(name.getAttribute('aria-describedby')?.split(' ')).toContain(error.id)
    expect((name as HTMLInputElement).value).toBe(' ')

    await user.type(name, 'Lyon')

    expect(screen.queryByText(message)).toBeNull()
    expect(name.getAttribute('aria-invalid')).toBeNull()
  })

  it('sans pays choisi : modifier le nom ne permet pas d’enregistrer', async () => {
    const server = fakeServer()
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const name = await screen.findByLabelText("Nom de l'établissement")
    await user.type(name, ' 2')

    expect(screen.getByRole('button', { name: 'Enregistrer' }).hasAttribute('disabled')).toBe(true)
    await user.click(screen.getByRole('combobox', { name: 'Pays' }))
    await user.click(await screen.findByRole('option', { name: 'Allemagne' }))
    expect(screen.getByRole('button', { name: 'Enregistrer' }).hasAttribute('disabled')).toBe(false)
    expect(server.puts).toEqual([])
  })

  it('formulaire non modifié : un rafraîchissement reprend les valeurs du serveur', async () => {
    const server = fakeServer({ configured: true })
    const queryClient = renderApp('/e/1/etablissement')

    const name = await screen.findByLabelText("Nom de l'établissement")
    expect((name as HTMLInputElement).value).toBe('Alliance de Lyon')

    // Un autre compte renomme l'établissement ; la page relit les réglages.
    server.settings = { ...server.settings, name: 'Alliance de Lyon-Centre', overtime_threshold_pct: 20 }
    await queryClient.invalidateQueries({ queryKey: ['establishments'] })

    await waitFor(() => expect((name as HTMLInputElement).value).toBe('Alliance de Lyon-Centre'))
    expect((screen.getByLabelText('Seuil de dépassement (%)') as HTMLInputElement).value).toBe('20')
    expect(screen.getByRole('button', { name: 'Enregistrer' }).hasAttribute('disabled')).toBe(true)
  })

  it('formulaire modifié : un rafraîchissement ne touche pas la saisie', async () => {
    const server = fakeServer({ configured: true })
    const queryClient = renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const threshold = await screen.findByLabelText('Seuil de dépassement (%)')
    await user.clear(threshold)
    await user.type(threshold, '30')
    server.settings = { ...server.settings, name: 'Autre nom' }
    await queryClient.invalidateQueries({ queryKey: ['establishments'] })

    await screen.findByRole('link', { name: 'Autre nom' })
    expect((threshold as HTMLInputElement).value).toBe('30')
    expect((screen.getByLabelText("Nom de l'établissement") as HTMLInputElement).value).toBe('Alliance de Lyon')
  })
})

describe('logo', () => {
  it('sans logo : marque au nom seul ; envoi d’un SVG : logo dans la marque', async () => {
    const server = fakeServer({ configured: true })
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const brand = await screen.findByRole('link', { name: 'Alliance de Lyon' })
    expect(brand.querySelector('img')).toBeNull()
    expect(await screen.findByText('Aucun logo.')).toBeTruthy()

    const svg = new File(['<svg xmlns="http://www.w3.org/2000/svg"/>'], 'logo.svg', { type: 'image/svg+xml' })
    await user.upload(screen.getByTestId('logo-input'), svg)

    expect(await screen.findByText('Logo enregistré.')).toBeTruthy()
    expect(server.uploads).toEqual([{ type: 'image/svg+xml', size: 0 }])
    await waitFor(() =>
      expect(screen.getByRole('link', { name: 'Alliance de Lyon' }).querySelector('img')?.getAttribute('src')).toBe(
        '/api/establishments/1/logo?v=v2',
      ),
    )
    expect(screen.getByRole('img', { name: 'Logo actuel' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Remplacer' })).toBeTruthy()
  })

  it('type de fichier vide : déduit de l’extension', () => {
    expect(logoMediaType(new File(['<svg/>'], 'Logo.SVG'))).toBe('image/svg+xml')
    expect(logoMediaType(new File(['x'], 'logo.png'))).toBe('image/png')
    expect(logoMediaType(new File(['x'], 'logo.png', { type: 'image/png' }))).toBe('image/png')
    expect(logoMediaType(new File(['x'], 'logo.gif'))).toBe('application/octet-stream')
  })

  it('logo refusé : message sous le champ', async () => {
    fakeServer({ configured: true })
    const fetchMock = mockApiOverride('PUT /api/establishments/1/logo', apiError(422, 'LOGO_TROP_LOURD'))
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    await screen.findByText('Aucun logo.')
    await user.upload(screen.getByTestId('logo-input'), new File(['x'], 'gros.png', { type: 'image/png' }))

    expect(await screen.findByText('Le logo dépasse 1 Mo. Choisir un fichier plus léger.')).toBeTruthy()
    expect(fetchMock).toHaveBeenCalled()
  })

  it('retirer le logo : la marque le perd', async () => {
    fakeServer({ configured: true, logo: true })
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const brand = await screen.findByRole('link', { name: 'Alliance de Lyon' })
    expect(brand.querySelector('img')?.getAttribute('src')).toBe('/api/establishments/1/logo?v=v1')
    expect(brand.querySelector('img')?.getAttribute('alt')).toBe('')

    await user.click(await screen.findByRole('button', { name: 'Retirer' }))

    expect(await screen.findByText('Logo retiré.')).toBeTruthy()
    await waitFor(() => expect(screen.getByRole('link', { name: 'Alliance de Lyon' }).querySelector('img')).toBeNull())
  })
})

describe('page sans établissement actif connu', () => {
  it('liste des établissements en échec après chargement : message d’indisponibilité', async () => {
    fakeServer({ configured: true })
    const queryClient = renderApp('/e/1/etablissement')
    await screen.findByLabelText("Nom de l'établissement")

    mockApiOverride('GET /api/establishments', apiError(500, 'ERREUR_INTERNE'))
    queryClient.removeQueries({ queryKey: ['establishments', 1, 'settings'] })
    await queryClient.invalidateQueries({ queryKey: ['establishments'], exact: true })
    await waitFor(() => expect(queryClient.getQueryState(['establishments'])?.status).toBe('error'))
    await queryClient.refetchQueries({ queryKey: ['establishments', 1, 'settings'] })

    expect(await screen.findByText('Réglages indisponibles. Réessayer plus tard.')).toBeTruthy()
  })
})

describe('accès retiré en cours de session', () => {
  it('404 ETABLISSEMENT_INTROUVABLE à l’enregistrement : liste relue, retour à /', async () => {
    const server = fakeServer({ configured: true, others: [NICE] })
    window.localStorage.setItem('edt.lastEstablishmentId', '1')
    renderApp('/e/1/etablissement')
    const user = userEvent.setup()

    const threshold = await screen.findByLabelText('Seuil de dépassement (%)')
    await user.clear(threshold)
    await user.type(threshold, '15')
    server.revoked = true
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))

    // Liste relue : seul Nice reste ouvert, `/` y mène directement.
    await waitFor(() => expect(location()).toBe('/e/2/mois'))
    expect(screen.getByRole('link', { name: 'Alliance de Nice' })).toBeTruthy()
  })
})

/** Remplace la réponse d'une route du serveur simulé courant. */
function mockApiOverride(key: string, handler: () => Response) {
  const fetchMock = vi.mocked(globalThis.fetch)
  const base = fetchMock.getMockImplementation()!
  fetchMock.mockImplementation(async (input, init) => {
    const request = input as Request
    if (`${request.method} ${new URL(request.url).pathname}` === key) return handler()
    return base(input, init)
  })
  return fetchMock
}
