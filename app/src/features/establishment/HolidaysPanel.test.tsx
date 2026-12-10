import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { toast } from 'sonner'
import { Toaster } from '@/components/ui/sonner'
import { dateGroup, dateText, typeDate } from '@/test/date-field'
import { json, mockApi, renderWithProviders } from '@/test/http'
import { HolidaysPanel } from './HolidaysPanel'

type Holiday = {
  date: string
  name: string
  origin: 'source' | 'manual'
  key: string
  corrected: boolean
  to_confirm: boolean
  kind: 'holiday' | 'workday'
}
type Deleted = { key: string; name: string; date: string; kind: 'holiday' | 'workday' }
type Load = { source: string; official: boolean; consulted_at: string; failed_source: string | null }
type Call = { method: string; path: string; search: string; body: unknown }

const BASE = '/api/establishments/1/holidays'

const source = (date: string, name: string, extra: Partial<Holiday> = {}): Holiday => ({
  date,
  name,
  origin: 'source',
  key: date,
  corrected: false,
  to_confirm: false,
  kind: 'holiday',
  ...extra,
})

const FRANCE_2027: Holiday[] = [
  source('2027-01-01', '1er janvier'),
  source('2027-05-01', '1er mai'),
  source('2027-07-14', '14 juillet'),
  source('2027-12-25', 'Jour de Noël'),
]
const OFFICIAL: Load = {
  source: 'calendrier.api.gouv.fr',
  official: true,
  consulted_at: '2026-11-29T10:00:00Z',
  failed_source: null,
}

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
  // Seule l'horloge est simulée (les minuteries restent réelles pour user-event).
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2027-03-29T10:00:00Z'))
})

afterEach(() => {
  vi.useRealTimers()
  // Le magasin de Sonner est global : un Toast resté d'un test (« Pont : ajout effectué. »)
  // reparaîtrait dans le Toaster du test suivant.
  toast.dismiss()
})

/**
 * Serveur simulé des jours fériés de l'établissement 1 : une liste par année. Les écritures
 * appliquent la correction demandée et renvoient la liste de l'année.
 */
function fakeHolidays({
  holidays = FRANCE_2027,
  load = OFFICIAL,
  reminders = [] as Holiday[],
  country = 'FR' as string | null,
  dateFormat = 'DD/MM/YYYY' as 'DD/MM/YYYY' | 'YYYY/MM/DD',
} = {}) {
  const state = {
    years: { 2027: holidays.map((h) => ({ ...h })) } as Record<number, Holiday[]>,
    /** Dates de la source supprimées, par année. */
    deleted: {} as Record<number, Deleted[]>,
    load: { ...load },
    reminders: [...reminders],
    calls: [] as Call[],
    /** Refus imposé à la prochaine écriture, puis oublié. */
    next: null as null | { status: number; code: string; params: Record<string, unknown> },
  }
  const list = (year: number) => ({
    year,
    country_code: country,
    holiday_zone: country === 'FR' ? 'metropole' : null,
    load: state.load,
    holidays: [...(state.years[year] ?? [])].sort((a, b) => a.date.localeCompare(b.date)),
    deleted: state.deleted[year] ?? [],
    reminders: state.reminders,
  })
  /** Dates de la source telles qu'elles ont été chargées, par date d'origine. */
  const originals = new Map(holidays.filter((h) => h.origin === 'source').map((h) => [h.key, h]))
  const addDays = (day: string, days: number) => {
    const next = new Date(`${day}T00:00:00Z`)
    next.setUTCDate(next.getUTCDate() + days)
    return next.toISOString().slice(0, 10)
  }
  const yearOf = (day: string) => Number(day.slice(0, 4))
  const keyOf = (path: string) => path.split('/')[6]

  mockApi({
    'GET /api/establishments/1/settings': () =>
      json(200, {
        name: 'Alliance de Lyon',
        country_code: country,
        holiday_zone: country === 'FR' ? 'metropole' : null,
        overtime_threshold_pct: 0,
        time_step_minutes: 30,
        date_input_format: dateFormat,
        has_logo: false,
      }),
    'GET /api/establishments/1/tabs': () => json(200, []),
  })
  const base = vi.mocked(globalThis.fetch).getMockImplementation()!
  vi.mocked(globalThis.fetch).mockImplementation(async (input, init) => {
    const request = input as Request
    const url = new URL(request.url)
    if (!url.pathname.startsWith(BASE)) return base(input, init)
    const body = request.method === 'GET' || request.method === 'DELETE' ? null : await request.json().catch(() => null)
    state.calls.push({ method: request.method, path: url.pathname, search: url.search, body })
    if (state.next && request.method !== 'GET') {
      const { status, code, params } = state.next
      state.next = null
      return json(status, { code, params, details: [] })
    }
    const sub = url.pathname.slice(BASE.length)
    const year = Number(url.searchParams.get('year'))
    if (request.method === 'GET' && sub === '') {
      state.years[year] ??= []
      return json(200, list(year))
    }
    if (request.method === 'POST' && sub === '/reload') {
      state.load = { ...state.load, consulted_at: '2027-03-29T10:00:00Z', failed_source: null, source: 'calendrier.api.gouv.fr', official: true }
      return json(200, list(year))
    }
    if (request.method === 'POST' && sub === '/manual') {
      const { start_date, end_date, name, kind } = body as {
        start_date: string
        end_date: string | null
        name: string
        kind?: Holiday['kind']
      }
      const days = [start_date]
      if (end_date) {
        for (let day = start_date; day < end_date; ) {
          const next = new Date(`${day}T00:00:00Z`)
          next.setUTCDate(next.getUTCDate() + 1)
          day = next.toISOString().slice(0, 10)
          days.push(day)
        }
      }
      const target = (state.years[yearOf(start_date)] ??= [])
      for (const day of days) {
        const index = target.findIndex((h) => h.date === day)
        if (index >= 0) target.splice(index, 1)
        target.push({
          date: day,
          name: name.trim(),
          origin: 'manual',
          key: day,
          corrected: false,
          to_confirm: false,
          kind: kind ?? 'holiday',
        })
      }
      return json(200, list(yearOf(start_date)))
    }
    const key = keyOf(url.pathname)
    const target = (state.years[yearOf(key)] ??= [])
    const removed = (state.deleted[yearOf(key)] ??= [])
    const origin = url.pathname.includes('/manual/') ? 'manual' : 'source'
    const notFound = () => json(404, { code: 'RESSOURCE_INTROUVABLE', params: {}, details: [] })
    if (url.pathname.endsWith('/override')) {
      // « Rétablir » ou « Revenir à la source » : la date telle qu'elle a été chargée.
      const original = originals.get(key)
      const gone = removed.findIndex((d) => d.key === key)
      const current = target.findIndex((h) => h.key === key && h.origin === 'source' && h.corrected)
      if (!original || (gone < 0 && current < 0)) return notFound()
      if (gone >= 0) removed.splice(gone, 1)
      if (current >= 0) target.splice(current, 1)
      target.push({ ...original })
      return json(200, list(yearOf(key)))
    }
    const index = target.findIndex((h) => h.key === key && h.origin === origin)
    if (index < 0) return notFound()
    if (url.pathname.endsWith('/shift')) {
      // Tout le bloc de dates « à confirmer » consécutives est déplacé et confirmé.
      const { days } = body as { days: number }
      const pending = (day: string) => target.find((h) => h.date === day && h.origin === 'source' && h.to_confirm)
      let first = target[index].date
      while (pending(addDays(first, -1))) first = addDays(first, -1)
      const block: Holiday[] = []
      for (let day = first; pending(day); day = addDays(day, 1)) block.push(pending(day)!)
      for (const member of block.length ? block : [target[index]]) {
        Object.assign(member, { date: addDays(member.date, days), corrected: true, to_confirm: false })
        state.reminders = state.reminders.filter((r) => r.key !== member.key)
      }
    } else if (request.method === 'DELETE') {
      const [gone] = target.splice(index, 1)
      if (origin === 'source')
        removed.push({ key: gone.key, name: originals.get(gone.key)?.name ?? gone.name, date: gone.key, kind: gone.kind })
    } else if (request.method === 'PUT') {
      const { name, date } = body as { name: string; date: string }
      target[index] = {
        ...target[index],
        name,
        date,
        key: origin === 'manual' ? date : target[index].key,
        corrected: origin === 'source',
        to_confirm: false,
      }
      state.reminders = state.reminders.filter((r) => r.key !== key)
    } else if (url.pathname.endsWith('/confirm')) {
      target[index] = { ...target[index], to_confirm: false }
      state.reminders = state.reminders.filter((r) => r.key !== key)
    }
    return json(200, list(yearOf(key)))
  })
  return state
}

function renderPanel() {
  renderWithProviders(
    <>
      <HolidaysPanel establishmentId={1} />
      <Toaster />
    </>,
  )
}

const rows = () => screen.getAllByRole('row').slice(1)
const row = (name: string) => {
  const found = rows().find((r) => within(r).queryByText(name))
  if (!found) throw new Error(`ligne « ${name} » introuvable`)
  return found
}

async function openMenu(user: ReturnType<typeof userEvent.setup>, name: RegExp) {
  await user.click(await screen.findByRole('button', { name }))
  return screen.findByRole('menu')
}

describe('chargement', () => {
  it("l'année en cours se charge seule, avec la source et la date de consultation", async () => {
    const server = fakeHolidays()
    renderPanel()

    expect(await screen.findByText('Source : calendrier.api.gouv.fr, consulté le 29 novembre 2026')).toBeTruthy()
    expect(server.calls[0]).toMatchObject({ method: 'GET', search: '?year=2027' })
    expect(rows()).toHaveLength(4)
    const juillet = row('14 juillet')
    expect(within(juillet).getByText('mercredi 14 juillet')).toBeTruthy()
    expect(within(juillet).getByText('Source officielle')).toBeTruthy()
  })

  it("sélecteur d'année : la précédente et les deux suivantes, l'année en cours par défaut", async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()

    const select = (await screen.findByLabelText('Année')) as HTMLSelectElement
    expect(select.value).toBe('2027')
    expect(Array.from(select.options, (o) => o.value)).toEqual(['2026', '2027', '2028', '2029'])
    await screen.findByText('14 juillet')

    await user.selectOptions(select, '2028')

    expect(await screen.findByText('Aucun jour férié pour 2028.')).toBeTruthy()
    expect(server.calls.at(-1)).toMatchObject({ method: 'GET', search: '?year=2028' })
  })

  it('repli python-holidays : origine « python-holidays » et bandeau de source indisponible', async () => {
    fakeHolidays({
      load: { source: 'python-holidays', official: false, consulted_at: '2027-01-12T08:00:00Z', failed_source: 'calendrier.api.gouv.fr' },
    })
    renderPanel()

    expect(
      await screen.findByText(
        'Source officielle indisponible (dernière consultation : 12 janvier 2027). Dates de repli : python-holidays. La saisie manuelle reste possible.',
      ),
    ).toBeTruthy()
    expect(within(row('14 juillet')).getByText('python-holidays')).toBeTruthy()
    // La saisie manuelle reste possible.
    expect((screen.getByRole('button', { name: 'Ajouter un jour férié' }) as HTMLButtonElement).disabled).toBe(false)
  })

  it('« Recharger depuis la source » relit la liste (corrections gardées côté serveur)', async () => {
    const server = fakeHolidays({
      load: { source: 'python-holidays', official: false, consulted_at: '2027-01-12T08:00:00Z', failed_source: 'calendrier.api.gouv.fr' },
    })
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText(/Source officielle indisponible/)

    await user.click(screen.getByRole('button', { name: 'Recharger depuis la source' }))

    expect(await screen.findByText('Jours fériés rechargés depuis la source.')).toBeTruthy()
    expect(server.calls.at(-1)).toMatchObject({ method: 'POST', path: `${BASE}/reload`, search: '?year=2027' })
    expect(screen.getByText('Source : calendrier.api.gouv.fr, consulté le 29 mars 2027')).toBeTruthy()
    expect(screen.queryByText(/Source officielle indisponible/)).toBeNull()
  })

  it('sans pays : renvoie vers Réglages, sans requête', async () => {
    const server = fakeHolidays({ country: null })
    renderPanel()

    expect(await screen.findByText("Choisir d'abord le pays de l'établissement dans l'onglet Réglages.")).toBeTruthy()
    expect(server.calls).toEqual([])
  })
})

describe('saisie manuelle', () => {
  it('ajouter un jour', async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')

    await user.click(screen.getByRole('button', { name: 'Ajouter un jour férié' }))
    const form = await screen.findByRole('form', { name: 'Ajouter un jour férié ou travaillé' })
    await typeDate(user, form, 'Jour', '07/05/2027')
    await user.type(within(form).getByLabelText('Nom'), "Pont de l'Ascension")
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    expect(await screen.findByText("Pont de l'Ascension : ajout effectué.")).toBeTruthy()
    expect(server.calls.at(-1)).toMatchObject({
      method: 'POST',
      path: `${BASE}/manual`,
      body: { start_date: '2027-05-07', end_date: null, name: "Pont de l'Ascension" },
    })
    expect(within(row("Pont de l'Ascension")).getByText('Ajouté à la main')).toBeTruthy()
    expect(screen.queryByRole('form', { name: 'Ajouter un jour férié ou travaillé' })).toBeNull()
  })

  it('ajouter une période : huit jours « Ajouté à la main »', async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')

    await user.click(screen.getByRole('button', { name: 'Ajouter un jour férié' }))
    const form = await screen.findByRole('form', { name: 'Ajouter un jour férié ou travaillé' })
    await user.click(within(form).getByLabelText('Une période'))
    await typeDate(user, form, 'Du', '24/12/2027')
    await typeDate(user, form, 'Au', '31/12/2027')
    await user.type(within(form).getByLabelText('Nom'), 'Fermeture de Noël')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    await screen.findByText('Fermeture de Noël : ajout effectué.')
    expect(server.calls.at(-1)?.body).toEqual({ start_date: '2027-12-24', end_date: '2027-12-31', name: 'Fermeture de Noël', kind: 'holiday' })
    expect(screen.getAllByText('Fermeture de Noël')).toHaveLength(8)
    expect(screen.getAllByText('Ajouté à la main')).toHaveLength(8)
  })

  it('« Une période » : « Au » suit « Du » quand il le précède', async () => {
    fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')

    await user.click(screen.getByRole('button', { name: 'Ajouter un jour férié' }))
    const form = await screen.findByRole('form', { name: 'Ajouter un jour férié ou travaillé' })
    await user.click(within(form).getByLabelText('Une période'))
    await typeDate(user, form, 'Du', '24/12/2027')
    expect(dateText(form, 'Au')).toBe('24/12/2027')

    await typeDate(user, form, 'Au', '31/12/2027')
    await typeDate(user, form, 'Du', '26/12/2027')
    expect(dateText(form, 'Au')).toBe('31/12/2027')
  })

  it('ajout refusé hors 422/409 : Toast de refus', async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')
    server.next = { status: 404, code: 'RESSOURCE_INTROUVABLE', params: {} }

    await user.click(screen.getByRole('button', { name: 'Ajouter un jour férié' }))
    const form = await screen.findByRole('form', { name: 'Ajouter un jour férié ou travaillé' })
    await user.type(within(form).getByLabelText('Nom'), 'Pont')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    await waitFor(() => expect(server.calls.at(-1)?.method).toBe('POST'))
    expect(await screen.findByText('La ressource demandée est introuvable.')).toBeTruthy()
  })

  it('nom vide : refus du serveur sous le champ Nom, formulaire gardé', async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')
    server.next = { status: 422, code: 'NOM_FERIE_INVALIDE', params: { field: 'name', max_length: 80 } }

    await user.click(screen.getByRole('button', { name: 'Ajouter un jour férié' }))
    const form = await screen.findByRole('form', { name: 'Ajouter un jour férié ou travaillé' })
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    const nom = within(form).getByLabelText('Nom')
    expect(await within(form).findByText('Le nom du jour férié doit compter entre 1 et 80 caractères.')).toBeTruthy()
    expect(nom.getAttribute('aria-invalid')).toBe('true')
  })

  it('période inversée : refus sous le champ Au', async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')
    server.next = { status: 422, code: 'PERIODE_FERIE_INVALIDE', params: { field: 'end_date', max_days: 366 } }

    await user.click(screen.getByRole('button', { name: 'Ajouter un jour férié' }))
    const form = await screen.findByRole('form', { name: 'Ajouter un jour férié ou travaillé' })
    await user.click(within(form).getByLabelText('Une période'))
    await user.type(within(form).getByLabelText('Nom'), 'Fermeture')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    await within(form).findByText('La fin de la période doit suivre son début, sur 366 jours au plus.')
    expect(dateGroup(form, 'Au').getAttribute('aria-invalid')).toBe('true')
  })

  it("supprimer une date de la source, après confirmation", async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')

    const menu = await openMenu(user, /Actions pour 14 juillet/)
    await user.click(within(menu).getByRole('menuitem', { name: 'Supprimer' }))
    const dialog = await screen.findByRole('alertdialog', { name: 'Supprimer 14 juillet ?' })
    expect(
      within(dialog).getByText(
        'Cette date de la source ne reviendra pas en rechargeant la liste. Elle restera visible, grisée, avec « Rétablir ».',
      ),
    ).toBeTruthy()
    await user.click(within(dialog).getByRole('button', { name: 'Supprimer' }))

    // Ligne grisée « Supprimé », avec « Rétablir » et sans menu.
    const gone = await screen.findByText('Supprimé')
    const deletedRow = row('14 juillet')
    expect(deletedRow.contains(gone)).toBe(true)
    expect(within(deletedRow).getByRole('button', { name: 'Rétablir 14 juillet le mercredi 14 juillet' })).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Actions pour 14 juillet/ })).toBeNull()
    expect(server.calls.at(-1)).toMatchObject({ method: 'DELETE', path: `${BASE}/source/2027-07-14` })
  })

  it('« Rétablir » une date de la source supprimée', async () => {
    const server = fakeHolidays()
    server.deleted[2027] = [{ key: '2027-07-14', name: '14 juillet', date: '2027-07-14', kind: 'holiday' }]
    server.years[2027] = server.years[2027].filter((h) => h.key !== '2027-07-14')
    renderPanel()
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Rétablir 14 juillet le mercredi 14 juillet' }))

    expect(await screen.findByText('14 juillet : date de la source rétablie.')).toBeTruthy()
    expect(screen.queryByText('Supprimé')).toBeNull()
    expect(within(row('14 juillet')).getByText('Source officielle')).toBeTruthy()
    expect(server.calls.at(-1)).toMatchObject({ method: 'DELETE', path: `${BASE}/source/2027-07-14/override` })
  })

  it('« Revenir à la source » sur une date corrigée', async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')
    // Une date non corrigée ne propose pas « Revenir à la source ».
    let menu = await openMenu(user, /Actions pour 14 juillet/)
    expect(within(menu).queryByRole('menuitem', { name: 'Revenir à la source' })).toBeNull()
    await user.keyboard('{Escape}')
    server.years[2027] = server.years[2027].map((h) =>
      h.key === '2027-07-14' ? { ...h, name: 'Fête nationale', corrected: true } : h,
    )
    await user.selectOptions(screen.getByLabelText('Année'), '2028')
    await user.selectOptions(screen.getByLabelText('Année'), '2027')

    menu = await openMenu(user, /Actions pour Fête nationale/)
    await user.click(within(menu).getByRole('menuitem', { name: 'Revenir à la source' }))

    expect(await screen.findByText("Fête nationale : date de la source rétablie telle qu'elle a été chargée.")).toBeTruthy()
    expect(within(row('14 juillet')).getByText('Source officielle')).toBeTruthy()
    expect(server.calls.filter((c) => c.method !== 'GET').at(-1)).toMatchObject({
      method: 'DELETE',
      path: `${BASE}/source/2027-07-14/override`,
    })
  })

  it('modifier puis supprimer un ajout à la main (routes /manual/)', async () => {
    const server = fakeHolidays({
      holidays: [...FRANCE_2027, { ...source('2027-06-01', 'Pont'), origin: 'manual' }],
    })
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('Pont')

    let menu = await openMenu(user, /Actions pour Pont/)
    expect(within(menu).queryByRole('menuitem', { name: 'Revenir à la source' })).toBeNull()
    await user.click(within(menu).getByRole('menuitem', { name: 'Modifier' }))
    const form = await screen.findByRole('form', { name: 'Corriger Pont' })
    const nom = within(form).getByLabelText('Nom')
    await user.clear(nom)
    await user.type(nom, 'Journée pédagogique')
    await typeDate(user, form, 'Date', '02/06/2027')
    await user.click(within(form).getByRole('button', { name: 'Enregistrer' }))

    expect(await screen.findByText('Journée pédagogique')).toBeTruthy()
    expect(server.calls.at(-1)).toMatchObject({
      method: 'PUT',
      path: `${BASE}/manual/2027-06-01`,
      body: { name: 'Journée pédagogique', date: '2027-06-02' },
    })

    menu = await openMenu(user, /Actions pour Journée pédagogique/)
    await user.click(within(menu).getByRole('menuitem', { name: 'Supprimer' }))
    const dialog = await screen.findByRole('alertdialog', { name: 'Supprimer Journée pédagogique ?' })
    expect(within(dialog).getByText('Ce jour ajouté à la main sera retiré de la liste.')).toBeTruthy()
    await user.click(within(dialog).getByRole('button', { name: 'Supprimer' }))

    await waitFor(() => expect(screen.queryByText('Journée pédagogique')).toBeNull())
    expect(screen.queryByText('Supprimé')).toBeNull()
    expect(server.calls.at(-1)).toMatchObject({ method: 'DELETE', path: `${BASE}/manual/2027-06-02` })
  })

  it("une période qui déborde sur l'année suivante : l'année suivante en cache est relue", async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')
    await user.selectOptions(screen.getByLabelText('Année'), '2028')
    await screen.findByText('Aucun jour férié pour 2028.')
    await user.selectOptions(screen.getByLabelText('Année'), '2027')
    await screen.findByText('14 juillet')
    server.years[2028] = [{ ...source('2028-01-01', 'Fermeture'), origin: 'manual' }]
    const before = server.calls.length

    await user.click(screen.getByRole('button', { name: 'Ajouter un jour férié' }))
    const form = await screen.findByRole('form', { name: 'Ajouter un jour férié ou travaillé' })
    await typeDate(user, form, 'Jour', '31/12/2027')
    await user.type(within(form).getByLabelText('Nom'), 'Fermeture')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))
    await screen.findByText('Fermeture : ajout effectué.')

    // 2028 (en cache, hors de l'écran) est relue aussitôt.
    await waitFor(() =>
      expect(
        server.calls.slice(before).some((c) => c.method === 'GET' && c.search === '?year=2028'),
      ).toBe(true),
    )
  })

  it('corriger le nom d’une date de la source : mention « Corrigé »', async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')

    const menu = await openMenu(user, /Actions pour 14 juillet/)
    await user.click(within(menu).getByRole('menuitem', { name: 'Corriger' }))
    const form = await screen.findByRole('form', { name: 'Corriger 14 juillet' })
    const nom = within(form).getByLabelText('Nom')
    await user.clear(nom)
    await user.type(nom, 'Fête nationale')
    await user.click(within(form).getByRole('button', { name: 'Enregistrer' }))

    expect(await screen.findByText('Source officielle · Corrigé')).toBeTruthy()
    expect(server.calls.at(-1)).toMatchObject({
      method: 'PUT',
      path: `${BASE}/source/2027-07-14`,
      body: { name: 'Fête nationale', date: '2027-07-14' },
    })
  })

  it('corriger le jour sur un autre férié : refus sous le champ Date', async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')
    server.next = { status: 409, code: 'DATE_FERIE_OCCUPEE', params: { field: 'date', date: '2027-05-01' } }

    const menu = await openMenu(user, /Actions pour 14 juillet/)
    await user.click(within(menu).getByRole('menuitem', { name: 'Corriger' }))
    const form = await screen.findByRole('form', { name: 'Corriger 14 juillet' })
    await typeDate(user, form, 'Date', '01/05/2027')
    await user.click(within(form).getByRole('button', { name: 'Enregistrer' }))

    expect(await within(form).findByText('Un autre jour férié ou jour travaillé tombe déjà ce jour-là.')).toBeTruthy()
    expect(dateGroup(form, 'Date').getAttribute('aria-invalid')).toBe('true')
  })
})

describe('format de saisie des dates', () => {
  it('format AAAA/MM/JJ : ajout d’un jour férié saisi « 2027/05/07 », envoyé en ISO', async () => {
    const server = fakeHolidays({ dateFormat: 'YYYY/MM/DD' })
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')

    await user.click(screen.getByRole('button', { name: 'Ajouter un jour férié' }))
    const form = await screen.findByRole('form', { name: 'Ajouter un jour férié ou travaillé' })
    expect(dateText(form, 'Jour')).toBe('2027/01/01')
    expect(within(form).getByText('AAAA/MM/JJ')).toBeTruthy()
    await typeDate(user, form, 'Jour', '2027/05/07')
    await user.type(within(form).getByLabelText('Nom'), 'Pont')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    await screen.findByText('Pont : ajout effectué.')
    expect(server.calls.at(-1)?.body).toEqual({ start_date: '2027-05-07', end_date: null, name: 'Pont', kind: 'holiday' })
  })

  const INCOMPLETE = 'Date incomplète ou inexistante : saisir une date au format JJ/MM/AAAA.'

  it('ajout avec « Jour » incomplet : erreur sous le champ, aucun envoi', async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')
    const before = server.calls.length

    await user.click(screen.getByRole('button', { name: 'Ajouter un jour férié' }))
    const form = await screen.findByRole('form', { name: 'Ajouter un jour férié ou travaillé' })
    const segments = within(dateGroup(form, 'Jour')).getAllByRole('spinbutton')
    await user.click(segments[1])
    await user.keyboard('{Backspace}')
    expect(dateText(form, 'Jour')).toBe('01/MM/2027')
    await user.type(within(form).getByLabelText('Nom'), 'Pont')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    const error = within(form).getByText(INCOMPLETE)
    const group = dateGroup(form, 'Jour')
    expect(group.getAttribute('aria-invalid')).toBe('true')
    expect(group.getAttribute('aria-describedby')?.split(' ')).toContain(error.id)
    expect(server.calls.slice(before).filter((call) => call.method !== 'GET')).toEqual([])
  })

  it('ajout d’une période avec « Au » incomplet : erreur sous « Au », aucun envoi', async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')
    const before = server.calls.length

    await user.click(screen.getByRole('button', { name: 'Ajouter un jour férié' }))
    const form = await screen.findByRole('form', { name: 'Ajouter un jour férié ou travaillé' })
    await user.click(within(form).getByLabelText('Une période'))
    await user.click(within(dateGroup(form, 'Au')).getAllByRole('spinbutton')[0])
    await user.keyboard('{Backspace}')
    await user.type(within(form).getByLabelText('Nom'), 'Fermeture')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    const group = dateGroup(form, 'Au')
    const error = within(group.parentElement!.parentElement!).getByText(INCOMPLETE)
    expect(group.getAttribute('aria-invalid')).toBe('true')
    expect(group.getAttribute('aria-describedby')?.split(' ')).toContain(error.id)
    expect(dateGroup(form, 'Du').getAttribute('aria-invalid')).toBeNull()
    expect(server.calls.slice(before).filter((call) => call.method !== 'GET')).toEqual([])
  })

  it('correction : la date s’affiche dans le format réglé', async () => {
    fakeHolidays({ dateFormat: 'YYYY/MM/DD' })
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')

    const menu = await openMenu(user, /Actions pour 14 juillet/)
    await user.click(within(menu).getByRole('menuitem', { name: 'Corriger' }))
    const form = await screen.findByRole('form', { name: 'Corriger 14 juillet' })
    expect(dateText(form, 'Date')).toBe('2027/07/14')
  })

  it('correction hors de l’année affichée : erreur sous le champ, aucun envoi', async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')
    const before = server.calls.length

    const menu = await openMenu(user, /Actions pour 14 juillet/)
    await user.click(within(menu).getByRole('menuitem', { name: 'Corriger' }))
    const form = await screen.findByRole('form', { name: 'Corriger 14 juillet' })
    await typeDate(user, form, 'Date', '14/07/2028')
    expect(within(form).getByText('Choisir une date entre le 01/01/2027 et le 31/12/2027.')).toBeTruthy()
    await user.click(within(form).getByRole('button', { name: 'Enregistrer' }))

    // Le message précis du champ prime sur celui du formulaire.
    expect(within(form).getByText('Choisir une date entre le 01/01/2027 et le 31/12/2027.')).toBeTruthy()
    expect(within(form).queryByText(/Date incomplète/)).toBeNull()
    expect(dateGroup(form, 'Date').getAttribute('aria-invalid')).toBe('true')
    expect(server.calls.slice(before).filter((call) => call.method !== 'GET')).toEqual([])
  })
})

describe('dates à confirmer', () => {
  const AID = source('2027-04-08', 'Aïd el-Fitr', { to_confirm: true })

  it('badge « À confirmer » et bandeau de rappel', async () => {
    fakeHolidays({ holidays: [AID], reminders: [AID] })
    renderPanel()

    expect(await screen.findByText('Aïd el-Fitr (à confirmer) le jeu. 8 avril')).toBeTruthy()
    expect(screen.getByRole('status', { name: 'Dates à confirmer dans les 14 prochains jours' })).toBeTruthy()
    expect(within(row('Aïd el-Fitr')).getByText('À confirmer')).toBeTruthy()
  })

  it('« Confirmer » la valide telle quelle ; le rappel disparaît', async () => {
    const server = fakeHolidays({ holidays: [AID], reminders: [AID] })
    renderPanel()
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Confirmer Aïd el-Fitr le jeudi 8 avril' }))

    await waitFor(() => expect(screen.queryByText('À confirmer')).toBeNull())
    expect(screen.queryByText('Aïd el-Fitr (à confirmer) le jeu. 8 avril')).toBeNull()
    expect(server.calls.at(-1)).toMatchObject({ method: 'POST', path: `${BASE}/source/2027-04-08/confirm` })
  })

  it('« Décaler d’un jour › Le lendemain » déplace et confirme ; le rappel disparaît', async () => {
    const server = fakeHolidays({ holidays: [AID], reminders: [AID] })
    renderPanel()
    const user = userEvent.setup()

    const menu = await openMenu(user, /Décaler Aïd el-Fitr d'un jour/)
    await user.click(within(menu).getByRole('menuitem', { name: 'Le lendemain' }))

    expect(await screen.findByText('vendredi 9 avril')).toBeTruthy()
    expect(within(row('Aïd el-Fitr')).getByText('Source officielle · Corrigé')).toBeTruthy()
    expect(screen.queryByText('À confirmer')).toBeNull()
    expect(screen.queryByRole('status', { name: 'Dates à confirmer dans les 14 prochains jours' })).toBeNull()
    expect(server.calls.at(-1)).toMatchObject({
      method: 'POST',
      path: `${BASE}/source/2027-04-08/shift`,
      body: { days: 1 },
    })
  })

  it('« Décaler d’un jour » sur une fête de plusieurs jours : tout le bloc est déplacé et confirmé', async () => {
    const server = fakeHolidays({
      holidays: [
        source('2027-03-09', 'Eid al-Fitr', { to_confirm: true }),
        source('2027-03-10', 'Eid al-Fitr Holiday', { to_confirm: true }),
        source('2027-03-11', 'Eid al-Fitr Holiday (2)', { to_confirm: true }),
      ],
    })
    renderPanel()
    const user = userEvent.setup()

    const menu = await openMenu(user, /Décaler Eid al-Fitr d'un jour/)
    await user.click(within(menu).getByRole('menuitem', { name: 'Le lendemain' }))

    expect(await screen.findByText('vendredi 12 mars')).toBeTruthy()
    expect(screen.queryByText('mardi 9 mars')).toBeNull()
    expect(screen.getAllByText('Source officielle · Corrigé')).toHaveLength(3)
    expect(screen.queryByText('À confirmer')).toBeNull()
    expect(server.calls.filter((c) => c.method !== 'GET')).toEqual([
      { method: 'POST', path: `${BASE}/source/2027-03-09/shift`, search: '', body: { days: 1 } },
    ])
  })

  it('« Décaler d’un jour › La veille »', async () => {
    const server = fakeHolidays({ holidays: [AID] })
    renderPanel()
    const user = userEvent.setup()

    const menu = await openMenu(user, /Décaler Aïd el-Fitr d'un jour/)
    await user.click(within(menu).getByRole('menuitem', { name: 'La veille' }))

    expect(await screen.findByText('mercredi 7 avril')).toBeTruthy()
    expect(server.calls.at(-1)).toMatchObject({ method: 'POST', path: `${BASE}/source/2027-04-08/shift`, body: { days: -1 } })
  })
})

describe('jours travaillés exceptionnels', () => {
  const CHINE_2027: Holiday[] = [
    source('2027-01-01', "New Year's Day"),
    source('2027-02-06', '', { kind: 'workday' }),
    source('2027-02-11', 'Chinese New Year'),
    source('2027-02-20', 'Rattrapage', { kind: 'workday', to_confirm: true }),
  ]

  it('badge « Jour travaillé » et origine dans le même tableau, triés par date', async () => {
    fakeHolidays({ holidays: CHINE_2027, country: 'CN' })
    renderPanel()
    await screen.findByText("New Year's Day")

    expect(rows().map((r) => within(r).getAllByRole('cell')[0].textContent)).toEqual([
      'vendredi 1 janvier',
      'samedi 6 février',
      'jeudi 11 février',
      'samedi 20 février',
    ])
    const sansNom = rows()[1]
    // Sans nom : « Jour travaillé » (badge : icône et libellé), avec son origine.
    expect(within(sansNom).getByText('Jour travaillé')).toBeTruthy()
    expect(within(sansNom).getByText('Source officielle')).toBeTruthy()
    expect(within(row('Rattrapage')).getByText('Jour travaillé')).toBeTruthy()
    expect(within(row("New Year's Day")).queryByText('Jour travaillé')).toBeNull()
    expect(screen.getByRole('button', { name: 'Actions pour Jour travaillé le samedi 6 février' })).toBeTruthy()
  })

  it('ni « Confirmer » ni « Décaler d’un jour » sur un jour travaillé', async () => {
    fakeHolidays({ holidays: CHINE_2027, country: 'CN' })
    renderPanel()
    await screen.findByText('Rattrapage')

    expect(within(row('Rattrapage')).queryByText('À confirmer')).toBeNull()
    expect(screen.queryByRole('button', { name: /^Confirmer/ })).toBeNull()
    expect(screen.queryByRole('button', { name: /^Décaler/ })).toBeNull()
  })

  it('ajouter un jour travaillé sans nom', async () => {
    const server = fakeHolidays({ holidays: CHINE_2027, country: 'CN' })
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText("New Year's Day")

    await user.click(screen.getByRole('button', { name: 'Ajouter un jour férié' }))
    const form = await screen.findByRole('form', { name: 'Ajouter un jour férié ou travaillé' })
    expect(within(form).getByLabelText('Nom')).toBeTruthy()
    await user.click(within(form).getByLabelText('Jour travaillé'))
    expect(within(form).getByLabelText('Nom (facultatif)')).toBeTruthy()
    await typeDate(user, form, 'Jour', '30/01/2027')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    expect(await screen.findByText('Jour travaillé : ajout effectué.')).toBeTruthy()
    expect(server.calls.at(-1)).toMatchObject({
      method: 'POST',
      path: `${BASE}/manual`,
      body: { start_date: '2027-01-30', end_date: null, name: '', kind: 'workday' },
    })
    const ajoute = rows().find((r) => within(r).queryByText('samedi 30 janvier'))!
    expect(within(ajoute).getByText('Jour travaillé')).toBeTruthy()
    expect(within(ajoute).getByText('Ajouté à la main')).toBeTruthy()
  })

  it('un jour férié reste le choix par défaut du formulaire', async () => {
    const server = fakeHolidays()
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText('14 juillet')

    await user.click(screen.getByRole('button', { name: 'Ajouter un jour férié' }))
    const form = await screen.findByRole('form', { name: 'Ajouter un jour férié ou travaillé' })
    expect((within(form).getByLabelText('Jour férié') as HTMLInputElement).checked).toBe(true)
    await typeDate(user, form, 'Jour', '07/05/2027')
    await user.type(within(form).getByLabelText('Nom'), 'Pont')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    await screen.findByText('Pont : ajout effectué.')
    expect(server.calls.at(-1)).toMatchObject({ body: { kind: 'holiday' } })
  })

  it('corriger un jour travaillé : le nom est facultatif', async () => {
    fakeHolidays({ holidays: CHINE_2027, country: 'CN' })
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText("New Year's Day")

    const menu = await openMenu(user, /Actions pour Jour travaillé le samedi 6 février/)
    await user.click(within(menu).getByRole('menuitem', { name: 'Corriger' }))

    const form = await screen.findByRole('form', { name: 'Corriger Jour travaillé' })
    expect(within(form).getByLabelText('Nom (facultatif)')).toBeTruthy()
    expect(within(form).queryByLabelText('Nom')).toBeNull()
  })

  it('jour travaillé supprimé : ligne grisée « Supprimé » avec « Rétablir »', async () => {
    fakeHolidays({ holidays: CHINE_2027, country: 'CN' })
    renderPanel()
    const user = userEvent.setup()
    await screen.findByText("New Year's Day")

    const menu = await openMenu(user, /Actions pour Jour travaillé le samedi 6 février/)
    await user.click(within(menu).getByRole('menuitem', { name: 'Supprimer' }))
    const dialog = await screen.findByRole('alertdialog')
    expect(within(dialog).getByText('Supprimer Jour travaillé ?')).toBeTruthy()
    await user.click(within(dialog).getByRole('button', { name: 'Supprimer' }))

    expect(await screen.findByRole('button', { name: 'Rétablir Jour travaillé le samedi 6 février' })).toBeTruthy()
    expect(screen.getByText('Supprimé')).toBeTruthy()
  })
})
