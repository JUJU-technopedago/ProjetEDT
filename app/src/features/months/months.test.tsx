import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '@/App'
import { dateText, typeDate } from '@/test/date-field'
import { LYON, SESSION, json, mockApi, renderWithProviders } from '@/test/http'
import { addMonths, defaultMonth, monthBounds, monthChoices } from './month-choices'

beforeAll(() => {
  // jsdom n'implémente ni ResizeObserver (Popover) ni scrollIntoView.
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver
  Element.prototype.scrollIntoView ??= () => {}
})

beforeEach(() => {
  // Aujourd'hui : mercredi 10 février 2027 (seule la date est simulée).
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date(2027, 1, 10, 12))
})

afterEach(() => {
  vi.useRealTimers()
})

const INTENSIF = { course_type_id: 1, name: 'Intensif matin', weekdays: [1, 2, 3, 4, 5], start_minute: 540, end_minute: 720, session_weeks: 4 }
const SOIR = { course_type_id: 2, name: 'Cours du soir', weekdays: [2, 4], start_minute: 1080, end_minute: 1200, session_weeks: 4 }

/** Aperçu simulé de mars 2027 : défauts, début modifié du 15 mars (hors mois), du 3 mars. */
function previewSession(base: typeof INTENSIF, start: string | undefined) {
  const defaults: Record<number, [string, string]> = { 1: ['2027-03-01', '2027-03-26'], 2: ['2027-03-02', '2027-03-25'] }
  if (start === '2027-03-15') {
    return {
      ...base,
      start_date: start,
      end_date: '2027-04-09',
      error: { code: 'SESSION_HORS_MOIS', params: { course_type: base.name, end_date: '2027-04-09' } },
    }
  }
  if (start === '2027-03-03') return { ...base, start_date: start, end_date: '2027-03-30', error: null }
  const [startDate, endDate] = defaults[base.course_type_id]
  return { ...base, start_date: startDate, end_date: endDate, error: null }
}

const MARCH = {
  month: '2027-03',
  status: 'preparing',
  manual_holidays: false,
  sessions: [
    { id: 1, course_type_id: 2, name: 'Cours du soir', weekdays: [2, 4], start_minute: 1080, end_minute: 1200, session_weeks: 4, planned_minutes: 960, start_date: '2027-03-02', end_date: '2027-03-25' },
    { id: 2, course_type_id: 1, name: 'Intensif matin', weekdays: [1, 2, 3, 4, 5], start_minute: 540, end_minute: 720, session_weeks: 4, planned_minutes: 3600, start_date: '2027-03-01', end_date: '2027-03-26' },
  ],
  tabs: [
    { tab: 'groupes', state: 'todo', summary: { code: 'ONGLET_MOIS_SESSIONS', params: { count: 2 } } },
    { tab: 'professeurs-du-mois', state: 'done', summary: { code: 'ONGLET_PROFESSEURS_FAIT', params: { count: 12 } } },
    { tab: 'feries-et-rattrapages', state: 'done', summary: { code: 'ONGLET_MOIS_FERIES', params: { count: 1 } } },
    { tab: 'planning', state: 'todo', summary: { code: 'ONGLET_MOIS_NON_GENERE', params: {} } },
  ],
  generate_blocked: { code: 'GENERATION_GROUPES_MANQUANTS', params: {}, tab: 'groupes' },
}

function fakeServer({
  months = [] as { month: string; status: string; session_count: number }[],
  missing = null as string[] | null,
  holidaysLoaded = true,
  countrySet = true,
} = {}) {
  const state = {
    months,
    holidaysLoaded,
    previews: [] as unknown[],
    creates: [] as unknown[],
    holidayLoads: [] as string[],
    /** Refus renvoyé à la prochaine création, puis oublié. */
    refuseCreate: null as { status: number; code: string; params?: Record<string, unknown> } | null,
    /** Aperçus suivants en échec (500). */
    failPreview: false,
  }
  const fetchMock = mockApi({
    'GET /api/auth/session': () => json(200, SESSION),
    'GET /api/establishments': () => json(200, [LYON]),
    'GET /api/establishments/1/settings': () =>
      json(200, {
        name: 'Alliance de Lyon',
        country_code: 'FR',
        holiday_zone: 'metropole',
        overtime_threshold_pct: 0,
        time_step_minutes: 30,
        date_input_format: 'DD/MM/YYYY',
        has_logo: false,
      }),
    'GET /api/establishments/1/planning-months': () =>
      json(200, {
        months: state.months,
        create_blocked: missing ? { code: 'CREATION_MOIS_IMPOSSIBLE', missing } : null,
      }),
    'GET /api/establishments/1/planning-months/2027-03': () => json(200, MARCH),
    'GET /api/establishments/1/holidays': (request) => {
      state.holidayLoads.push(new URL(request.url).searchParams.get('year') ?? '')
      state.holidaysLoaded = true
      return json(200, {
        year: 2027,
        country_code: 'FR',
        holiday_zone: 'metropole',
        load: { source: 'calendrier.api.gouv.fr', official: true, consulted_at: '2027-02-10T10:00:00Z', failed_source: null },
        holidays: [],
        deleted: [],
        reminders: [],
      })
    },
  })
  const base = fetchMock.getMockImplementation()!
  fetchMock.mockImplementation(async (input, init) => {
    const request = input as Request
    const pathname = new URL(request.url).pathname
    if (request.method === 'POST' && pathname === '/api/establishments/1/planning-months/preview') {
      const body = (await request.json()) as { month: string; starts: { course_type_id: number; start_date: string }[] }
      state.previews.push(body)
      if (state.failPreview) return json(500, { code: 'ERREUR_INTERNE', params: {}, details: [] })
      const starts = Object.fromEntries(body.starts.map((s) => [s.course_type_id, s.start_date]))
      return json(200, {
        month: body.month,
        exists: state.months.some((m) => m.month === body.month),
        sessions: [previewSession(SOIR, starts[2]), previewSession(INTENSIF, starts[1])],
        holidays: { year: 2027, country_set: countrySet, loaded: state.holidaysLoaded },
      })
    }
    if (request.method === 'POST' && pathname === '/api/establishments/1/planning-months') {
      state.creates.push(await request.json())
      if (state.refuseCreate) {
        const { status, code, params = {} } = state.refuseCreate
        state.refuseCreate = null
        if (code === 'MOIS_DEJA_CREE') state.months = [{ month: '2027-03', status: 'preparing', session_count: 1 }]
        return json(status, { code, params, details: [] })
      }
      state.months = [{ month: '2027-03', status: 'preparing', session_count: 2 }]
      return json(201, MARCH)
    }
    return base(input, init)
  })
  return state
}

const location = () => screen.getByTestId('location').textContent

function renderApp(entry: string) {
  return renderWithProviders(<App />, { entry })
}

async function openDialog() {
  const user = userEvent.setup()
  await user.click(await screen.findByRole('button', { name: 'Créer un mois' }))
  const dialog = await screen.findByRole('dialog', { name: 'Créer un mois' })
  return { user, dialog }
}

describe('mois proposés', () => {
  it('du mois précédent au mois courant + 12 ; défaut : premier non créé dès le mois prochain', () => {
    const choices = monthChoices('2027-02-10')
    expect(choices).toHaveLength(14)
    expect(choices[0]).toBe('2027-01')
    expect(choices.at(-1)).toBe('2028-02')
    expect(defaultMonth('2027-02-10', new Set())).toBe('2027-03')
    expect(defaultMonth('2027-02-10', new Set(['2027-03', '2027-04']))).toBe('2027-05')
    expect(defaultMonth('2027-12-01', new Set())).toBe('2028-01')
    expect(addMonths('2027-01', -1)).toBe('2026-12')
    expect(monthBounds('2028-02')).toEqual({ first: '2028-02-01', last: '2028-02-29' })
  })
})

describe('liste des mois', () => {
  it('« Créer un mois » désactivé, la raison nomme ce qui manque', async () => {
    fakeServer({ missing: ['rooms', 'teachers'] })
    renderApp('/e/1/mois')

    const button = await screen.findByRole('button', { name: 'Créer un mois' })
    await waitFor(() => expect((button as HTMLButtonElement).disabled).toBe(true))
    expect(screen.getByText(/Pour créer un mois, ajoutez d'abord une salle et un professeur actif\./)).toBeTruthy()
    expect(button.getAttribute('aria-describedby')).toBeTruthy()
    expect(screen.getByRole('link', { name: "Compléter l'établissement" }).getAttribute('href')).toBe('/e/1/etablissement')
    expect(screen.getByText('Aucun mois de planification.')).toBeTruthy()
  })

  it('chaque mois avec son statut et ses sessions, du plus récent au plus ancien', async () => {
    fakeServer({
      months: [
        { month: '2027-04', status: 'preparing', session_count: 1 },
        { month: '2027-03', status: 'preparing', session_count: 2 },
      ],
    })
    renderApp('/e/1/mois')

    const list = await screen.findByRole('list', { name: /Mois de planification/ })
    const links = within(list).getAllByRole('link')
    expect(links.map((link) => link.textContent)).toEqual([
      'avril 2027En préparation1 session',
      'mars 2027En préparation2 sessions',
    ])
    expect(links[1].getAttribute('href')).toBe('/e/1/mois/2027-03?onglet=groupes')
  })
})

describe('dialogue Créer un mois', () => {
  it('mois existants grisés « Déjà créé », défaut : premier mois non créé', async () => {
    fakeServer({ months: [{ month: '2027-03', status: 'preparing', session_count: 2 }] })
    renderApp('/e/1/mois')
    const { dialog } = await openDialog()

    const select = within(dialog).getByRole('combobox', { name: 'Mois' }) as HTMLSelectElement
    expect(select.value).toBe('2027-04')
    const march = within(select).getByRole('option', { name: 'mars 2027 · Déjà créé' }) as HTMLOptionElement
    expect(march.disabled).toBe(true)
    expect(within(select).getAllByRole('option')).toHaveLength(14)
  })

  it('cocher un type : début et fin affichés, fin en lecture seule ; hors mois signalé sur la ligne', async () => {
    const server = fakeServer()
    renderApp('/e/1/mois')
    const { user, dialog } = await openDialog()

    const submit = within(dialog).getByRole('button', { name: 'Créer' }) as HTMLButtonElement
    const intensif = await within(dialog).findByRole('checkbox', { name: /Intensif matin/ })
    expect(submit.disabled).toBe(true)
    expect(within(dialog).getByText('Cocher au moins un type de cours.')).toBeTruthy()

    await user.click(intensif)
    const row = within(dialog).getByTestId('session-1')
    expect(dateText(row, 'Début de Intensif matin')).toBe('01/03/2027')
    const end = within(row).getByRole('status', { name: 'Fin : vendredi 26 mars 2027' })
    expect(end.textContent).toBe('vendredi 26 mars')
    // La fin n'est pas un champ de saisie.
    expect(within(end).queryByRole('textbox')).toBeNull()
    expect(within(end).queryByRole('spinbutton')).toBeNull()
    await waitFor(() => expect(submit.disabled).toBe(false))

    await typeDate(user, row, 'Début de Intensif matin', '15032027')

    const alert = await within(row).findByRole('alert')
    expect(alert.textContent).toBe(
      'La session « Intensif matin » sort du mois (fin le vendredi 9 avril 2027). Choisir une autre date de début.',
    )
    expect(submit.disabled).toBe(true)
    expect(server.creates).toEqual([])
    expect(server.previews.at(-1)).toEqual({ month: '2027-03', starts: [{ course_type_id: 1, start_date: '2027-03-15' }] })
  })

  it('créer : la page du mois s’ouvre sur l’onglet Groupes', async () => {
    const server = fakeServer()
    renderApp('/e/1/mois')
    const { user, dialog } = await openDialog()

    await user.click(await within(dialog).findByRole('checkbox', { name: /Intensif matin/ }))
    await user.click(within(dialog).getByRole('checkbox', { name: /Cours du soir/ }))
    await typeDate(user, within(dialog).getByTestId('session-1'), 'Début de Intensif matin', '03032027')
    await waitFor(() => expect(within(dialog).getByText('mardi 30 mars')).toBeTruthy())
    const submit = within(dialog).getByRole('button', { name: 'Créer' }) as HTMLButtonElement
    await waitFor(() => expect(submit.disabled).toBe(false))
    await user.click(submit)

    await screen.findByRole('heading', { level: 1, name: 'Mars 2027' })
    expect(location()).toBe('/e/1/mois/2027-03?onglet=groupes')
    expect(server.creates).toEqual([
      {
        month: '2027-03',
        sessions: [
          { course_type_id: 2, start_date: null },
          { course_type_id: 1, start_date: '2027-03-03' },
        ],
        manual_holidays: false,
      },
    ])
  })

  async function submitIntensif() {
    const { user, dialog } = await openDialog()
    await user.click(await within(dialog).findByRole('checkbox', { name: /Intensif matin/ }))
    const submit = within(dialog).getByRole('button', { name: 'Créer' }) as HTMLButtonElement
    await waitFor(() => expect(submit.disabled).toBe(false))
    await user.click(submit)
    return { user, dialog }
  }

  it('refus 409 MOIS_DEJA_CREE : alerte dans le dialogue, qui reste ouvert ; la liste est relue', async () => {
    const server = fakeServer()
    server.refuseCreate = { status: 409, code: 'MOIS_DEJA_CREE', params: { month: '2027-03' } }
    renderApp('/e/1/mois')
    const { dialog } = await submitIntensif()

    await waitFor(() =>
      expect(within(dialog).getAllByRole('alert').map((a) => a.textContent)).toContain('Ce mois de planification existe déjà.'),
    )
    expect(screen.getByRole('dialog', { name: 'Créer un mois' })).toBeTruthy()
    expect(location()).toBe('/e/1/mois')
    // Liste relue : mars 2027 apparaît derrière le dialogue.
    await waitFor(() => expect(screen.getByText('mars 2027')).toBeTruthy())
  })

  it('refus 422 SESSION_HORS_MOIS : message sur la ligne du type de cours', async () => {
    const server = fakeServer()
    server.refuseCreate = {
      status: 422,
      code: 'SESSION_HORS_MOIS',
      params: { course_type: 'Intensif matin', end_date: '2027-04-09' },
    }
    renderApp('/e/1/mois')
    const { dialog } = await submitIntensif()

    const alert = await within(within(dialog).getByTestId('session-1')).findByRole('alert')
    expect(alert.textContent).toContain('La session « Intensif matin » sort du mois (fin le vendredi 9 avril 2027).')
    expect(within(dialog).getByTestId('session-2').querySelector('[role="alert"]')).toBeNull()
  })

  it('refus 404 (type de cours disparu) : alerte et aperçu relu', async () => {
    const server = fakeServer()
    server.refuseCreate = { status: 404, code: 'RESSOURCE_INTROUVABLE' }
    renderApp('/e/1/mois')
    const { dialog } = await submitIntensif()

    expect(await within(dialog).findByText("Un type de cours coché n'existe plus. Vérifier les sessions puis recommencer.")).toBeTruthy()
    // Un aperçu à l'ouverture, un second relu après le refus.
    await waitFor(() => expect(server.previews).toHaveLength(2))
    expect(location()).toBe('/e/1/mois')
  })

  it('aperçu en échec : alerte et « Réessayer », plus de texte de chargement', async () => {
    const server = fakeServer()
    server.failPreview = true
    renderApp('/e/1/mois')
    const { user, dialog } = await openDialog()

    expect(await within(dialog).findByText("Les sessions n'ont pas pu être calculées.")).toBeTruthy()
    expect(within(dialog).queryByText('Calcul des sessions…')).toBeNull()

    server.failPreview = false
    await user.click(within(dialog).getByRole('button', { name: 'Réessayer' }))
    expect(await within(dialog).findByRole('checkbox', { name: /Intensif matin/ })).toBeTruthy()
  })

  it('jours fériés non chargés : « Charger les jours fériés de 2027 » ou la saisie à la main', async () => {
    const server = fakeServer({ holidaysLoaded: false })
    renderApp('/e/1/mois')
    const { user, dialog } = await openDialog()

    await user.click(await within(dialog).findByRole('checkbox', { name: /Cours du soir/ }))
    expect(await within(dialog).findByText('Les jours fériés de 2027 ne sont pas chargés.')).toBeTruthy()
    const submit = within(dialog).getByRole('button', { name: 'Créer' }) as HTMLButtonElement
    expect(submit.disabled).toBe(true)

    // La case de saisie à la main suffit à permettre la création.
    const manual = within(dialog).getByRole('checkbox', { name: 'Je saisirai les jours fériés à la main' })
    await user.click(manual)
    await waitFor(() => expect(submit.disabled).toBe(false))
    await user.click(manual)
    expect(submit.disabled).toBe(true)

    await user.click(within(dialog).getByRole('button', { name: 'Charger les jours fériés de 2027' }))

    await waitFor(() => expect(within(dialog).queryByText('Les jours fériés de 2027 ne sont pas chargés.')).toBeNull())
    expect(server.holidayLoads).toEqual(['2027'])
    await waitFor(() => expect(submit.disabled).toBe(false))
  })

  it('pays non réglé : pas de bouton de chargement, seulement la saisie à la main', async () => {
    fakeServer({ holidaysLoaded: false, countrySet: false })
    renderApp('/e/1/mois')
    const { dialog } = await openDialog()

    expect(await within(dialog).findByText(/Le pays de l'établissement n'est pas réglé/)).toBeTruthy()
    expect(within(dialog).queryByRole('button', { name: /Charger les jours fériés/ })).toBeNull()
    expect(within(dialog).getByRole('checkbox', { name: 'Je saisirai les jours fériés à la main' })).toBeTruthy()
  })
})

describe('page d’un mois', () => {
  it('URL avec le mois et l’onglet ; « En préparation » ; « Générer » désactivé avec sa raison', async () => {
    fakeServer({ months: [{ month: '2027-03', status: 'preparing', session_count: 2 }] })
    renderApp('/e/1/mois/2027-03')

    expect(await screen.findByRole('heading', { level: 1, name: 'Mars 2027' })).toBeTruthy()
    expect(await screen.findByText('En préparation')).toBeTruthy()
    const generate = screen.getByRole('button', { name: 'Générer le planning' }) as HTMLButtonElement
    expect(generate.disabled).toBe(true)
    const reason = document.getElementById(generate.getAttribute('aria-describedby') ?? '')
    expect(reason?.textContent).toContain('Ajoutez des groupes à chaque session.')
    expect(screen.getByRole('link', { name: 'Compléter : Groupes' }).getAttribute('href')).toBe('/e/1/mois/2027-03?onglet=groupes')

    // Groupes : onglet par défaut, sessions figées.
    expect(screen.getByRole('tab', { name: 'Groupes, à faire, 2 sessions' }).getAttribute('aria-selected')).toBe('true')
    expect(screen.getByRole('tab', { name: 'Professeurs du mois, terminé, 12 professeurs' })).toBeTruthy()
    expect(screen.getByRole('tab', { name: 'Fériés et rattrapages, terminé, 1 jour férié' })).toBeTruthy()
    expect(screen.getByRole('tab', { name: 'Planning, à faire, Pas encore généré' })).toBeTruthy()
    const sessions = screen.getByRole('list', { name: 'Sessions du mois' })
    expect(within(sessions).getByText('Intensif matin · mars 2027')).toBeTruthy()
    expect(within(sessions).getByText('Du lundi 1 mars au vendredi 26 mars')).toBeTruthy()
    expect(within(sessions).getByText('lun. mar. mer. jeu. ven. · 9 h–12 h')).toBeTruthy()

    await userEvent.setup().click(screen.getByRole('tab', { name: /^Planning/ }))
    expect(location()).toBe('/e/1/mois/2027-03?onglet=planning')
  })

  it('onglet lu dans l’URL', async () => {
    fakeServer()
    renderApp('/e/1/mois/2027-03?onglet=feries-et-rattrapages')

    const tab = await screen.findByRole('tab', { name: /^Fériés et rattrapages/ })
    expect(tab.getAttribute('aria-selected')).toBe('true')
  })

  it.each(['/e/1/mois/2027-04', '/e/1/mois/mars'])('mois inconnu ou mal formé %s : introuvable', async (entry) => {
    fakeServer()
    renderApp(entry)

    expect(await screen.findByText('Ce mois de planification est introuvable.')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Revenir aux mois de planification' }).getAttribute('href')).toBe('/e/1/mois')
  })
})
