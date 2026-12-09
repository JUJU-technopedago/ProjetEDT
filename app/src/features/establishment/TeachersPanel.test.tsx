import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { toast } from 'sonner'
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { Toaster } from '@/components/ui/sonner'
import { dateGroup, dateText, typeDate } from '@/test/date-field'
import { json, newQueryClient, renderWithProviders } from '@/test/http'
import { tabsQueryKey } from './establishment-api'
import { TeachersPanel } from './TeachersPanel'

type State = {
  first_name: string
  last_name: string
  allowed_levels: string[]
  preferred_levels: string[]
  planned_minutes: number
  archived: boolean
}
type Teacher = State & { id: number }
type Slot = { weekday: number; start_minute: number; end_minute: number }
type Schedule = { weekdays: number[]; start_minute: number; end_minute: number }
type Call = { method: string; path: string; body: unknown }
type AbsenceBody = { start_date: string; start_minute: number; end_date: string; end_minute: number }
type Absence = AbsenceBody & { id: number; teacher_id: number }

const TEACHERS = '/api/establishments/1/teachers'

const SOPHIE: State = {
  first_name: 'Sophie',
  last_name: 'MARTIN',
  allowed_levels: ['A1', 'A2', 'B1'],
  preferred_levels: ['B1'],
  planned_minutes: 1920,
  archived: false,
}
const PAUL: State = {
  first_name: 'Paul',
  last_name: 'DURAND',
  allowed_levels: ['C1'],
  preferred_levels: [],
  planned_minutes: 600,
  archived: false,
}

const fieldsOf = ({ archived: _archived, ...fields }: State) => fields
const shortName = (t: Teacher) => `${t.first_name} ${t.last_name[0]}.`

/** Serveur simulé des professeurs de l'établissement 1 (indisponibilités et horaires de cours compris). */
function fakeTeachers(
  initial: State[] = [],
  {
    slots = {},
    courseTypes = [],
    timeStep = 30,
    dateFormat = 'DD/MM/YYYY',
    absences = [],
  }: {
    slots?: Record<number, Slot[]>
    courseTypes?: Schedule[]
    timeStep?: 30 | 60
    dateFormat?: 'DD/MM/YYYY' | 'YYYY/MM/DD'
    absences?: Absence[]
  } = {},
) {
  const state = {
    teachers: initial.map((s, index) => ({ ...s, id: index + 1 })) as Teacher[],
    nextId: initial.length + 1,
    calls: [] as Call[],
    /** Indisponibilités récurrentes par professeur. */
    slots: { ...slots },
    /** Refus imposé à la prochaine écriture, puis oublié. */
    next: null as null | { code: string; params: Record<string, unknown>; status?: number },
    /** Absences datées (story 2.7), tous professeurs. */
    absences: [...absences],
    nextAbsenceId: Math.max(0, ...absences.map((a) => a.id)) + 1,
  }
  const absenceOut = ({ teacher_id: _teacher, ...absence }: Absence) => absence
  const chronological = (list: Absence[]) =>
    [...list].sort((a, b) => `${a.start_date} ${a.start_minute}`.localeCompare(`${b.start_date} ${b.start_minute}`))
  const withName = (t: Teacher) => {
    const own = chronological(state.absences.filter((a) => a.teacher_id === t.id))
    const next = own.find((a) => a.end_date >= '2026-12-07')
    return {
      ...t,
      display_name: shortName(t),
      weekly_unavailability: state.slots[t.id] ?? [],
      next_absence: next ? absenceOut(next) : null,
      absence_count: own.length,
    }
  }
  const refuse = (code: string, params: Record<string, unknown> = {}, status = 422) =>
    json(status, { code, params, details: [] })

  vi.mocked(globalThis.fetch).mockImplementation(async (input) => {
    const request = input as Request
    const url = new URL(request.url)
    const path = url.pathname
    if (request.method === 'GET' && path === '/api/establishments/1/settings') {
      return json(200, {
        name: 'Alliance de Lyon',
        country_code: 'FR',
        holiday_zone: 'metropole',
        overtime_threshold_pct: 0,
        time_step_minutes: timeStep,
        date_input_format: dateFormat,
        has_logo: false,
      })
    }
    if (request.method === 'GET' && path === '/api/establishments/1/course-types') {
      return json(
        200,
        courseTypes.map((schedule, index) => ({
          id: index + 1,
          name: `Cours ${index + 1}`,
          session_weeks: 4,
          planned_minutes: 600,
          ...schedule,
        })),
      )
    }
    if (request.method === 'GET' && path === TEACHERS) {
      const all = url.searchParams.get('include_archived') === 'true'
      const sorted = state.teachers
        .filter((teacher) => all || !teacher.archived)
        .sort((a, b) => a.last_name.localeCompare(b.last_name, 'fr', { numeric: true }))
      return json(200, sorted.map(withName))
    }
    const absencesMatch = /^\/api\/establishments\/1\/teachers\/(\d+)\/absences(?:\/(\d+))?(?:\/(restore))?$/.exec(path)
    if (request.method === 'GET' && absencesMatch) {
      const teacherId = Number(absencesMatch[1])
      return json(200, chronological(state.absences.filter((a) => a.teacher_id === teacherId)).map(absenceOut))
    }
    const body =
      (request.method === 'POST' && /\/(archive|unarchive)$/.test(path)) || request.method === 'DELETE'
        ? undefined
        : await request.json()
    state.calls.push({ method: request.method, path, body })
    const forced = state.next
    state.next = null
    if (forced) return refuse(forced.code, forced.params, forced.status)
    if (absencesMatch) {
      const teacherId = Number(absencesMatch[1])
      const absenceId = absencesMatch[2] ? Number(absencesMatch[2]) : undefined
      const current = state.absences.find((a) => a.id === absenceId && a.teacher_id === teacherId)
      if (request.method === 'POST' && absenceId === undefined) {
        const created = { ...(body as AbsenceBody), id: state.nextAbsenceId++, teacher_id: teacherId }
        state.absences.push(created)
        return json(201, absenceOut(created))
      }
      if (request.method === 'PUT' && current) {
        Object.assign(current, body as AbsenceBody)
        return json(200, absenceOut(current))
      }
      if (request.method === 'DELETE' && current) {
        state.absences = state.absences.filter((a) => a !== current)
        return new Response(null, { status: 204 })
      }
      if (request.method === 'POST' && absencesMatch[3] && absenceId !== undefined && !current) {
        state.absences.push({ ...(body as AbsenceBody), id: absenceId, teacher_id: teacherId })
        return new Response(null, { status: 204 })
      }
    }
    const match = /^\/api\/establishments\/1\/teachers(?:\/(\d+))?(?:\/(restore|archive|unarchive|unavailability))?$/.exec(path)
    const id = match?.[1] ? Number(match[1]) : undefined
    const action = match?.[2]
    const current = state.teachers.find((teacher) => teacher.id === id)
    if (request.method === 'POST' && path === TEACHERS) {
      const created = { ...(body as Omit<State, 'archived'>), archived: false, id: state.nextId++ }
      state.teachers.push(created)
      return json(201, withName(created))
    }
    if (request.method === 'PUT' && current && !current.archived && action === 'unavailability') {
      state.slots[current.id] = (body as { weekly_unavailability: Slot[] }).weekly_unavailability
      return json(200, withName(current))
    }
    if (request.method === 'PUT' && current && !action) {
      const updated = { ...current, ...(body as Omit<State, 'archived'>) }
      state.teachers = state.teachers.map((t) => (t.id === id ? updated : t))
      return json(200, withName(updated))
    }
    if (request.method === 'POST' && current && (action === 'archive' || action === 'unarchive')) {
      current.archived = action === 'archive'
      return json(200, withName(current))
    }
    if (request.method === 'POST' && current && action === 'restore') {
      const { expected, previous } = body as { expected: State; previous: State | null }
      if (JSON.stringify({ ...current, id: undefined }) !== JSON.stringify({ ...expected, id: undefined })) {
        return refuse('ANNULATION_IMPOSSIBLE')
      }
      state.teachers = state.teachers.filter((t) => t.id !== id)
      if (previous) state.teachers.push({ ...previous, id: id! })
      return new Response(null, { status: 204 })
    }
    return json(404, { code: 'RESSOURCE_INTROUVABLE', params: {}, details: [] })
  })
  return state
}

function renderPanel() {
  const queryClient = newQueryClient()
  const invalidate = vi.spyOn(queryClient, 'invalidateQueries')
  renderWithProviders(
    <>
      <TeachersPanel establishmentId={1} />
      <Toaster />
    </>,
    { queryClient },
  )
  return { invalidate }
}

const field = (column: string, row: string) => screen.getByRole('textbox', { name: `${column}, ${row}` })
const levels = (row: string) => screen.getByRole('toolbar', { name: `Niveaux, ${row}` })
const pills = (row: string) =>
  within(levels(row))
    .getAllByRole('button')
    .map((button) => button.getAttribute('aria-label'))
const pill = (row: string, level: string) =>
  within(levels(row)).getByRole('button', { name: new RegExp(`^${level}, `) })

beforeAll(() => {
  // jsdom n'implémente ni la capture du pointeur (Toast Sonner, menu Radix) ni ResizeObserver.
  Element.prototype.setPointerCapture ??= () => {}
  Element.prototype.releasePointerCapture ??= () => {}
  Element.prototype.hasPointerCapture ??= () => false
  Element.prototype.scrollIntoView ??= () => {}
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver
})

afterEach(() => {
  toast.dismiss()
})

describe('onglet Professeurs', () => {
  it('état vide : « Aucun professeur. Ajouter un professeur. »', async () => {
    fakeTeachers()
    const user = userEvent.setup()
    renderPanel()

    expect(await screen.findByText('Aucun professeur.')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Ajouter un professeur.' }))

    expect(document.activeElement).toBe(field('Prénom', 'nouvelle ligne'))
  })

  it('Sophie MARTIN saisie au clavier seul : enregistrée avec son #id', async () => {
    const server = fakeTeachers()
    const user = userEvent.setup()
    const { invalidate } = renderPanel()
    await user.click(await screen.findByRole('button', { name: 'Ajouter un professeur.' }))

    await user.keyboard('Sophie')
    await user.tab()
    await user.keyboard('MARTIN')
    await user.tab()
    // Un seul arrêt de tabulation pour les niveaux : A1, puis flèches et Espace.
    expect(document.activeElement).toBe(pill('nouvelle ligne', 'A1'))
    await user.keyboard(' {ArrowRight} {ArrowRight}  ')
    expect(pills('nouvelle ligne')).toEqual([
      'A1, autorisé',
      'A2, autorisé',
      'B1, préféré',
      'B2, non autorisé',
      'C1, non autorisé',
      'C2, non autorisé',
    ])
    await user.tab()
    expect(document.activeElement).toBe(field('Volume habituel par mois (heures)', 'nouvelle ligne'))
    await user.keyboard('32{Enter}')

    await waitFor(() => expect(server.calls).toEqual([{ method: 'POST', path: TEACHERS, body: fieldsOf(SOPHIE) }]))
    expect(await screen.findByText('#1')).toBeTruthy()
    expect(await screen.findByText('Sophie M. : ajout effectué.')).toBeTruthy()
    expect(field('NOM', 'Sophie MARTIN #1')).toBeTruthy()
    await waitFor(() => expect(document.activeElement).toBe(field('Prénom', 'nouvelle ligne')))
    expect(invalidate).toHaveBeenCalledWith({ queryKey: tabsQueryKey(1) })
  })

  it('pastilles à la souris : non autorisé → autorisé → préféré → non autorisé', async () => {
    fakeTeachers([PAUL])
    const user = userEvent.setup()
    renderPanel()
    await screen.findByRole('toolbar', { name: 'Niveaux, Paul DURAND #1' })
    const row = 'Paul DURAND #1'

    expect(pill(row, 'B2').getAttribute('aria-label')).toBe('B2, non autorisé')
    await user.click(pill(row, 'B2'))
    expect(pill(row, 'B2').getAttribute('aria-label')).toBe('B2, autorisé')
    await user.click(pill(row, 'B2'))
    expect(pill(row, 'B2').getAttribute('aria-label')).toBe('B2, préféré')
    expect(pill(row, 'B2').textContent).toBe('B2★')
    await user.click(pill(row, 'B2'))
    expect(pill(row, 'B2').getAttribute('aria-label')).toBe('B2, non autorisé')
  })

  it('pastille B1 « préféré » : Espace la ramène à « non autorisé »', async () => {
    fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    const row = 'Sophie MARTIN #1'
    await screen.findByRole('toolbar', { name: `Niveaux, ${row}` })
    expect(pill(row, 'B1').getAttribute('aria-label')).toBe('B1, préféré')

    pill(row, 'A1').focus()
    await user.keyboard('{ArrowRight}{ArrowRight} ')

    expect(document.activeElement).toBe(pill(row, 'B1'))
    expect(pill(row, 'B1').getAttribute('aria-label')).toBe('B1, non autorisé')
  })

  it('préféré non autorisé refusé : erreur sous Niveaux', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    const row = 'Sophie MARTIN #1'
    await screen.findByRole('toolbar', { name: `Niveaux, ${row}` })
    pill(row, 'C2').focus()
    server.next = { code: 'NIVEAU_PREFERE_NON_AUTORISE', params: { field: 'preferred_levels' } }

    await user.keyboard(' {Enter}')

    const error = await screen.findByRole('alert')
    expect(error.textContent).toBe('Un niveau préféré doit aussi être autorisé.')
    // Champ API `preferred_levels` : l'erreur va sous la cellule Niveaux.
    expect(levels(row).getAttribute('aria-describedby')).toBe(error.id)
    expect(levels(row).getAttribute('aria-invalid')).toBe('true')
    expect(field('Prénom', row).getAttribute('aria-invalid')).toBeNull()
    expect(document.activeElement).toBe(pill(row, 'C2'))
    expect(server.calls[0].body).toEqual({ ...fieldsOf(SOPHIE), allowed_levels: ['A1', 'A2', 'B1', 'C2'] })
  })

  it('volume en heures décimales : envoyé en minutes', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    const volume = await screen.findByRole('textbox', { name: 'Volume habituel par mois (heures), Sophie MARTIN #1' })
    expect((volume as HTMLInputElement).value).toBe('32')

    await user.clear(volume)
    await user.keyboard('16,5{Enter}')

    await waitFor(() => expect(server.calls).toHaveLength(1))
    expect(server.calls[0].body).toEqual({ ...fieldsOf(SOPHIE), planned_minutes: 990 })
    expect(await screen.findByText('Sophie M. : modification effectuée.')).toBeTruthy()
  })

  it('aucun bouton Supprimer : le menu de la ligne propose « Archiver »', async () => {
    fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()

    await user.click(await screen.findByRole('button', { name: 'Actions pour Sophie MARTIN #1' }))

    expect(screen.queryByRole('button', { name: /Supprimer/ })).toBeNull()
    expect(screen.getAllByRole('menuitem').map((item) => item.textContent)).toEqual(['Archiver'])
  })

  it('Archiver puis Annuler : Toast « Sophie M. : archivage effectué. », professeur rétabli', async () => {
    const server = fakeTeachers([SOPHIE, PAUL])
    const user = userEvent.setup()
    const { invalidate } = renderPanel()

    await user.click(await screen.findByRole('button', { name: 'Actions pour Sophie MARTIN #1' }))
    await user.click(screen.getByRole('menuitem', { name: 'Archiver' }))

    await waitFor(() => expect(server.calls).toEqual([{ method: 'POST', path: `${TEACHERS}/1/archive`, body: undefined }]))
    await waitFor(() => expect(screen.queryByRole('toolbar', { name: 'Niveaux, Sophie MARTIN #1' })).toBeNull())
    expect(await screen.findByText('Sophie M. : archivage effectué.')).toBeTruthy()
    expect(invalidate).toHaveBeenCalledWith({ queryKey: tabsQueryKey(1) })

    await user.click(screen.getByRole('button', { name: 'Annuler' }))

    await waitFor(() =>
      expect(server.calls.at(-1)).toEqual({
        method: 'POST',
        path: `${TEACHERS}/1/restore`,
        body: { expected: { ...SOPHIE, archived: true }, previous: SOPHIE },
      }),
    )
    expect(await screen.findByRole('toolbar', { name: 'Niveaux, Sophie MARTIN #1' })).toBeTruthy()
  })

  it('« Afficher les archivés » : archivés sous le tableau, en lecture seule, puis Réactiver', async () => {
    const server = fakeTeachers([{ ...SOPHIE, archived: true }, PAUL])
    const user = userEvent.setup()
    renderPanel()
    await screen.findByRole('toolbar', { name: 'Niveaux, Paul DURAND #2' })
    expect(screen.queryByText(/archivé\)/)).toBeNull()

    await user.click(screen.getByRole('checkbox', { name: 'Afficher les archivés' }))

    const archived = await screen.findByRole('table', { name: 'Professeurs archivés' })
    expect(within(archived).getByText('MARTIN (archivé)')).toBeTruthy()
    expect(within(archived).queryByRole('textbox')).toBeNull()
    expect(within(archived).getByText('A1, autorisé ; A2, autorisé ; B1, préféré')).toBeTruthy()
    expect(screen.queryByRole('toolbar', { name: /Sophie/ })).toBeNull()

    await user.click(within(archived).getByRole('button', { name: 'Actions pour Sophie MARTIN #1' }))
    await user.click(screen.getByRole('menuitem', { name: 'Réactiver' }))

    await waitFor(() => expect(server.calls).toEqual([{ method: 'POST', path: `${TEACHERS}/1/unarchive`, body: undefined }]))
    expect(await screen.findByText('Sophie M. : réactivation effectuée.')).toBeTruthy()
    expect(await screen.findByRole('toolbar', { name: 'Niveaux, Sophie MARTIN #1' })).toBeTruthy()
    expect(await screen.findByText('Aucun professeur archivé.')).toBeTruthy()
  })

  it('archiver une ligne en cours de saisie : seul l’archivage part', async () => {
    const server = fakeTeachers([SOPHIE, PAUL])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('textbox', { name: 'Prénom, Sophie MARTIN #1' }))
    await user.keyboard('X')

    await user.click(screen.getByRole('button', { name: 'Actions pour Sophie MARTIN #1' }))
    await user.click(screen.getByRole('menuitem', { name: 'Archiver' }))

    await waitFor(() => expect(screen.queryByRole('toolbar', { name: 'Niveaux, Sophie MARTIN #1' })).toBeNull())
    expect(server.calls).toEqual([{ method: 'POST', path: `${TEACHERS}/1/archive`, body: undefined }])
  })

  it('Annuler une modification : état complet précédent demandé au serveur', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    const volume = await screen.findByRole('textbox', { name: 'Volume habituel par mois (heures), Sophie MARTIN #1' })
    await user.clear(volume)
    await user.keyboard('40{Enter}')
    await screen.findByText('Sophie M. : modification effectuée.')

    await user.click(screen.getByRole('button', { name: 'Annuler' }))

    await waitFor(() =>
      expect(server.calls.at(-1)).toEqual({
        method: 'POST',
        path: `${TEACHERS}/1/restore`,
        body: { expected: { ...SOPHIE, planned_minutes: 2400 }, previous: SOPHIE },
      }),
    )
    await waitFor(() =>
      expect(
        (
          screen.getByRole('textbox', {
            name: 'Volume habituel par mois (heures), Sophie MARTIN #1',
          }) as HTMLInputElement
        ).value,
      ).toBe('32'),
    )
  })

  it('Annuler une réactivation : le professeur repart aux archivés', async () => {
    const server = fakeTeachers([{ ...SOPHIE, archived: true }, PAUL])
    const user = userEvent.setup()
    renderPanel()
    await screen.findByRole('toolbar', { name: 'Niveaux, Paul DURAND #2' })
    await user.click(screen.getByRole('checkbox', { name: 'Afficher les archivés' }))
    const archived = await screen.findByRole('table', { name: 'Professeurs archivés' })
    await user.click(within(archived).getByRole('button', { name: 'Actions pour Sophie MARTIN #1' }))
    await user.click(screen.getByRole('menuitem', { name: 'Réactiver' }))
    await screen.findByText('Sophie M. : réactivation effectuée.')
    expect(await screen.findByRole('toolbar', { name: 'Niveaux, Sophie MARTIN #1' })).toBeTruthy()

    await user.click(screen.getByRole('button', { name: 'Annuler' }))

    await waitFor(() =>
      expect(server.calls.at(-1)).toEqual({
        method: 'POST',
        path: `${TEACHERS}/1/restore`,
        body: { expected: SOPHIE, previous: { ...SOPHIE, archived: true } },
      }),
    )
    await waitFor(() => expect(screen.queryByRole('toolbar', { name: 'Niveaux, Sophie MARTIN #1' })).toBeNull())
    expect(await screen.findByText('MARTIN (archivé)')).toBeTruthy()
  })

  it('Annuler une création : la ligne disparaît', async () => {
    const server = fakeTeachers([PAUL])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('button', { name: 'Ajouter un professeur' }))
    await user.keyboard('Sophie')
    await user.tab()
    await user.keyboard('MARTIN')
    await user.tab()
    await user.keyboard(' ')
    await user.tab()
    await user.keyboard('32{Enter}')
    await screen.findByText('Sophie M. : ajout effectué.')

    await user.click(screen.getByRole('button', { name: 'Annuler' }))

    await waitFor(() =>
      expect(server.calls.at(-1)).toEqual({
        method: 'POST',
        path: `${TEACHERS}/2/restore`,
        body: {
          expected: { ...SOPHIE, allowed_levels: ['A1'], preferred_levels: [] },
          previous: null,
        },
      }),
    )
    await waitFor(() => expect(screen.queryByRole('toolbar', { name: 'Niveaux, Sophie MARTIN #2' })).toBeNull())
  })
})

describe('indisponibilités récurrentes', () => {
  const ROW = 'Sophie MARTIN #1'
  const openButton = (row = ROW) => screen.findByRole('button', { name: `Indisponibilités de ${row}` })
  const sheet = () => screen.getByRole('dialog', { name: 'Indisponibilités de Sophie M.' })
  const gridCell = (name: string) => within(sheet()).getByRole('gridcell', { name: new RegExp(`^${name}, `) })
  const isOn = (name: string) => gridCell(name).getAttribute('aria-label')!.includes(', indisponible')

  it('sans plage : « Toujours disponible » ; coché au clavier puis enregistré → résumé et Toast sans « Annuler »', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()

    expect(await screen.findByText('Toujours disponible')).toBeTruthy()
    await user.click(await openButton())
    // La grille attend le pas de saisie des réglages.
    await within(sheet()).findByRole('grid')
    expect(sheet()).toBeTruthy()

    // Une seule tabulation entre dans la grille, après les deux actions.
    within(sheet()).getByRole('button', { name: 'Copier le lundi sur toute la semaine' }).focus()
    await user.tab()
    await user.tab()
    expect(document.activeElement).toBe(gridCell('Lundi 7 h–7 h 30'))
    // Mardi 9 h, puis sélection jusqu'à 11 h 30–12 h, et Espace.
    await user.keyboard('{ArrowRight}{ArrowDown}{ArrowDown}{ArrowDown}{ArrowDown}')
    await user.keyboard('{Shift>}{ArrowDown}{ArrowDown}{ArrowDown}{ArrowDown}{ArrowDown}{/Shift} ')
    expect(isOn('Mardi 9 h–9 h 30')).toBe(true)
    expect(isOn('Mardi 11 h 30–12 h')).toBe(true)
    expect(isOn('Mardi 12 h–12 h 30')).toBe(false)

    await user.click(within(sheet()).getByRole('button', { name: 'Enregistrer' }))

    await waitFor(() =>
      expect(server.calls).toEqual([
        {
          method: 'PUT',
          path: `${TEACHERS}/1/unavailability`,
          body: { weekly_unavailability: [{ weekday: 2, start_minute: 540, end_minute: 720 }] },
        },
      ]),
    )
    expect(await screen.findByText('Indisponible : mar. 9 h–12 h')).toBeTruthy()
    const toastText = await screen.findByText('Sophie M. : indisponibilités enregistrées.')
    expect(toastText).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Annuler' })).toBeNull()
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('plus de deux plages : les deux premières, puis « + N »', async () => {
    fakeTeachers([SOPHIE], {
      slots: {
        1: [
          { weekday: 1, start_minute: 420, end_minute: 480 },
          { weekday: 2, start_minute: 540, end_minute: 600 },
          { weekday: 3, start_minute: 600, end_minute: 660 },
          { weekday: 5, start_minute: 900, end_minute: 960 },
        ],
      },
    })
    renderPanel()

    expect(await screen.findByText('Indisponible : lun. 7 h–8 h, mar. 9 h–10 h + 2')).toBeTruthy()
  })

  it('fermer avec des modifications : confirmation ; « Continuer la saisie » garde la grille', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await openButton())
    // La grille attend le pas de saisie des réglages.
    await within(sheet()).findByRole('grid')
    await user.click(gridCell('Mercredi 8 h–8 h 30'))
    expect(isOn('Mercredi 8 h–8 h 30')).toBe(true)

    // Échap : confirmation.
    await user.keyboard('{Escape}')
    const alert = await screen.findByRole('alertdialog', { name: 'Fermer sans enregistrer ?' })
    await user.click(within(alert).getByRole('button', { name: 'Continuer la saisie' }))
    await waitFor(() => expect(screen.queryByRole('alertdialog')).toBeNull())
    expect(isOn('Mercredi 8 h–8 h 30')).toBe(true)

    // ✕ : confirmation, puis « Fermer sans enregistrer ».
    await user.click(within(sheet()).getByRole('button', { name: 'Fermer' }))
    const again = await screen.findByRole('alertdialog', { name: 'Fermer sans enregistrer ?' })
    await user.click(within(again).getByRole('button', { name: 'Fermer sans enregistrer' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(server.calls).toEqual([])
    expect(screen.getByText('Toujours disponible')).toBeTruthy()
  })

  it('enregistrement refusé : Toast du code, le panneau reste ouvert avec la saisie', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await openButton())
    // La grille attend le pas de saisie des réglages.
    await within(sheet()).findByRole('grid')
    const save = within(sheet()).getByRole('button', { name: 'Enregistrer' })
    // Sans modification, rien à enregistrer.
    expect((save as HTMLButtonElement).disabled).toBe(true)
    await user.click(gridCell('Mardi 9 h–9 h 30'))
    server.next = { code: 'INDISPONIBILITE_INVALIDE', params: { field: 'weekday', index: 0, step_minutes: 30 } }

    await user.click(save)

    expect(
      await screen.findByText(
        'Indisponibilité invalide : du lundi au samedi, de 7 h à 22 h, par pas de 30 min, la fin après le début.',
      ),
    ).toBeTruthy()
    expect(server.calls).toHaveLength(1)
    expect(sheet()).toBeTruthy()
    expect(isOn('Mardi 9 h–9 h 30')).toBe(true)
    expect(screen.getByText('Toujours disponible')).toBeTruthy()
  })

  it('sélection Maj+flèches puis Tab hors de la grille : Échap ferme le panneau', async () => {
    fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await openButton())
    // La grille attend le pas de saisie des réglages.
    await within(sheet()).findByRole('grid')
    gridCell('Lundi 7 h–7 h 30').focus()

    await user.keyboard('{Shift>}{ArrowDown}{ArrowRight}{/Shift}')
    await user.tab()
    expect(within(sheet()).queryAllByRole('gridcell', { selected: true })).toHaveLength(0)
    await user.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(screen.queryByRole('alertdialog')).toBeNull()
  })

  it('fermer sans modification : aucune confirmation', async () => {
    fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await openButton())
    // La grille attend le pas de saisie des réglages.
    await within(sheet()).findByRole('grid')

    await user.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(screen.queryByRole('alertdialog')).toBeNull()
  })

  it('Échap pendant un glisser : le geste est abandonné, le panneau reste ouvert', async () => {
    fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await openButton())
    // La grille attend le pas de saisie des réglages.
    await within(sheet()).findByRole('grid')

    await user.pointer([
      { keys: '[MouseLeft>]', target: gridCell('Lundi 9 h–9 h 30') },
      { target: gridCell('Mardi 10 h–10 h 30') },
    ])
    await user.keyboard('{Escape}')
    await user.pointer({ keys: '[/MouseLeft]', target: gridCell('Mardi 10 h–10 h 30') })

    expect(sheet()).toBeTruthy()
    expect(screen.queryByRole('alertdialog')).toBeNull()
    expect(isOn('Lundi 9 h–9 h 30')).toBe(false)
  })

  it('copier le lundi sur toute la semaine, puis tout effacer : seule la saisie change', async () => {
    const server = fakeTeachers([SOPHIE], { slots: { 1: [{ weekday: 1, start_minute: 420, end_minute: 480 }] } })
    const user = userEvent.setup()
    renderPanel()
    await user.click(await openButton())
    // La grille attend le pas de saisie des réglages.
    await within(sheet()).findByRole('grid')

    await user.click(within(sheet()).getByRole('button', { name: 'Copier le lundi sur toute la semaine' }))
    expect(isOn('Samedi 7 h 30–8 h')).toBe(true)
    expect(isOn('Mardi 7 h–7 h 30')).toBe(true)
    expect(server.calls).toEqual([])

    await user.click(within(sheet()).getByRole('button', { name: 'Enregistrer' }))
    await waitFor(() => expect(server.calls).toHaveLength(1))
    expect(server.calls[0].body).toEqual({
      weekly_unavailability: [1, 2, 3, 4, 5, 6].map((weekday) => ({ weekday, start_minute: 420, end_minute: 480 })),
    })
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())

    await user.click(await openButton())
    // La grille attend le pas de saisie des réglages.
    await within(sheet()).findByRole('grid')
    await user.click(within(sheet()).getByRole('button', { name: 'Tout effacer' }))
    expect(isOn('Lundi 7 h–7 h 30')).toBe(false)
    await user.click(within(sheet()).getByRole('button', { name: 'Enregistrer' }))

    await waitFor(() => expect(server.calls).toHaveLength(2))
    expect(server.calls[1].body).toEqual({ weekly_unavailability: [] })
    expect(await screen.findByText('Toujours disponible')).toBeTruthy()
  })

  it('horaires des types de cours hachurés en repère', async () => {
    fakeTeachers([SOPHIE], { courseTypes: [{ weekdays: [2, 4], start_minute: 540, end_minute: 600 }] })
    const user = userEvent.setup()
    renderPanel()
    await user.click(await openButton())
    // La grille attend le pas de saisie des réglages.
    await within(sheet()).findByRole('grid')

    await waitFor(() =>
      expect(gridCell('Mardi 9 h–9 h 30').getAttribute('aria-label')).toBe(
        'Mardi 9 h–9 h 30, disponible, horaire de cours',
      ),
    )
    expect(gridCell('Jeudi 9 h 30–10 h').className).toContain('unavailability-cell-hatched')
    expect(gridCell('Mardi 10 h–10 h 30').className).not.toContain('unavailability-cell-hatched')
    expect(gridCell('Lundi 9 h–9 h 30').className).not.toContain('unavailability-cell-hatched')
  })

  it('établissement réglé à 1 h : quinze lignes (7 h–8 h … 21 h–22 h), plages envoyées sur l’heure', async () => {
    const server = fakeTeachers([SOPHIE], { timeStep: 60 })
    const user = userEvent.setup()
    renderPanel()
    await user.click(await openButton())
    await within(sheet()).findByRole('grid')

    expect(within(sheet()).getAllByRole('gridcell')).toHaveLength(90)
    expect(gridCell('Lundi 7 h–8 h')).toBeTruthy()
    expect(gridCell('Samedi 21 h–22 h')).toBeTruthy()
    gridCell('Mardi 9 h–10 h').focus()
    await user.keyboard('{Shift>}{ArrowDown}{ArrowDown}{/Shift} ')
    await user.click(within(sheet()).getByRole('button', { name: 'Enregistrer' }))

    await waitFor(() =>
      expect(server.calls).toEqual([
        {
          method: 'PUT',
          path: `${TEACHERS}/1/unavailability`,
          body: { weekly_unavailability: [{ weekday: 2, start_minute: 540, end_minute: 720 }] },
        },
      ]),
    )
  })

  it('archivés : résumé en lecture seule, sans bouton', async () => {
    fakeTeachers([PAUL, { ...SOPHIE, archived: true }], {
      slots: { 2: [{ weekday: 2, start_minute: 540, end_minute: 720 }] },
    })
    const user = userEvent.setup()
    renderPanel()
    await openButton('Paul DURAND #1')

    await user.click(screen.getByRole('checkbox', { name: 'Afficher les archivés' }))

    expect(await screen.findByText('Indisponible : mar. 9 h–12 h')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /^Indisponibilités de Sophie/ })).toBeNull()
  })
})

describe('absences datées', () => {
  const ROW = 'Sophie MARTIN #1'
  const openButton = (row = ROW) => screen.findByRole('button', { name: `Absences de ${row}` })
  const sheet = () => screen.getByRole('dialog', { name: 'Absences de Sophie M.' })
  const inSheet = () => within(sheet())
  const absence = (start_date: string, start_minute: number, end_date: string, end_minute: number, id = 1) => ({
    id,
    teacher_id: 1,
    start_date,
    start_minute,
    end_date,
    end_minute,
  })

  async function openSheet(user: ReturnType<typeof userEvent.setup>) {
    await user.click(await openButton())
    await inSheet().findByRole('button', { name: '+ Absence' })
  }

  it('Sheet sans champ motif ; un jour par défaut, journée entière → puce « mer. 10 mars · journée »', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    expect(await screen.findByText('Aucune absence')).toBeTruthy()
    await openSheet(user)

    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    const form = inSheet().getByRole('form', { name: 'Nouvelle absence' })
    expect(within(form).getByRole('radio', { name: 'Un jour' })).toHaveProperty('checked', true)
    expect(within(form).getByRole('checkbox', { name: 'Journée entière' })).toHaveProperty('checked', true)
    expect(within(form).queryByLabelText(/motif/i)).toBeNull()
    expect(within(form).queryByLabelText('Part à')).toBeNull()
    await typeDate(user, form, 'Jour', '10/03/2027')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    await waitFor(() =>
      expect(server.calls).toEqual([
        {
          method: 'POST',
          path: `${TEACHERS}/1/absences`,
          body: { start_date: '2027-03-10', start_minute: 0, end_date: '2027-03-10', end_minute: 1440 },
        },
      ]),
    )
    expect(await inSheet().findByRole('button', { name: "Modifier l'absence : mer. 10 mars · journée" })).toBeTruthy()
    expect(await screen.findByText('Sophie M. : absence ajoutée (mer. 10 mars · journée).')).toBeTruthy()
  })

  it('un jour, plage horaire 9 h–12 h', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)

    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    const form = inSheet().getByRole('form', { name: 'Nouvelle absence' })
    await typeDate(user, form, 'Jour', '10/03/2027')
    await user.click(within(form).getByRole('checkbox', { name: 'Journée entière' }))
    expect(within(form).queryByLabelText('Part à')).toBeNull()
    await user.type(within(form).getByLabelText('Heure de début'), '09:00')
    await user.type(within(form).getByLabelText('Heure de fin'), '12:00')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    await waitFor(() =>
      expect(server.calls.at(-1)?.body).toEqual({
        start_date: '2027-03-10',
        start_minute: 540,
        end_date: '2027-03-10',
        end_minute: 720,
      }),
    )
    expect(await inSheet().findByRole('button', { name: "Modifier l'absence : mer. 10 mars · 9 h–12 h" })).toBeTruthy()
  })

  it('une période : une case par date ; départ décoché « Part à » 13:00, retour en journée entière', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)

    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    const form = inSheet().getByRole('form', { name: 'Nouvelle absence' })
    await user.click(within(form).getByRole('radio', { name: 'Une période' }))
    // Groupe de la date, de sa case « Journée entière » et de son heure ; le champ de date y est imbriqué.
    const from = within(form).getAllByRole('group', { name: 'Du' })[0]
    const to = within(form).getAllByRole('group', { name: 'Au' })[0]
    await typeDate(user, from, 'Du', '03/03/2027')
    // « Au » a suivi « Du » ; il est retapé.
    expect(dateText(to, 'Au')).toBe('03/03/2027')
    await typeDate(user, to, 'Au', '14/03/2027')
    expect(within(from).getByRole('checkbox', { name: 'Journée entière' })).toHaveProperty('checked', true)
    expect(within(to).getByRole('checkbox', { name: 'Journée entière' })).toHaveProperty('checked', true)
    await user.click(within(from).getByRole('checkbox', { name: 'Journée entière' }))
    expect(within(form).queryByLabelText('Revient à')).toBeNull()
    const leaves = within(from).getByLabelText('Part à')
    expect(leaves).toHaveProperty('required', true)
    await user.type(leaves, '13:00')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    await waitFor(() =>
      expect(server.calls.at(-1)?.body).toEqual({
        start_date: '2027-03-03',
        start_minute: 780,
        end_date: '2027-03-14',
        end_minute: 1440,
      }),
    )
    expect(await inSheet().findByRole('button', { name: "Modifier l'absence : 3 mars 13 h – 14 mars" })).toBeTruthy()
  })

  it('une période : retour décoché « Revient à » 13:00 le 14 mars', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)

    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    const form = inSheet().getByRole('form', { name: 'Nouvelle absence' })
    await user.click(within(form).getByRole('radio', { name: 'Une période' }))
    await typeDate(user, form, 'Du', '03/03/2027')
    const to = within(form).getAllByRole('group', { name: 'Au' })[0]
    await typeDate(user, to, 'Au', '14/03/2027')
    await user.click(within(to).getByRole('checkbox', { name: 'Journée entière' }))
    expect(within(form).queryByLabelText('Part à')).toBeNull()
    await user.type(within(to).getByLabelText('Revient à'), '13:00')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    await waitFor(() =>
      expect(server.calls.at(-1)?.body).toEqual({
        start_date: '2027-03-03',
        start_minute: 0,
        end_date: '2027-03-14',
        end_minute: 780,
      }),
    )
  })

  it('refus 422 : erreur sous le champ concerné, la saisie reste', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)
    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    const form = inSheet().getByRole('form', { name: 'Nouvelle absence' })
    await typeDate(user, form, 'Jour', '10/03/2027')
    await user.click(within(form).getByRole('checkbox', { name: 'Journée entière' }))
    await user.type(within(form).getByLabelText('Heure de début'), '09:00')
    await user.type(within(form).getByLabelText('Heure de fin'), '09:00')
    server.next = { code: 'ABSENCE_INVALIDE', params: { field: 'end_minute' } }

    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    const error = await within(form).findByText('Le retour doit suivre le départ.')
    const endTime = within(form).getByLabelText('Heure de fin')
    expect(endTime.getAttribute('aria-describedby')).toBe(error.id)
    expect(endTime.getAttribute('aria-invalid')).toBe('true')
    expect(dateText(form, 'Jour')).toBe('10/03/2027')
  })

  it('chevauchement refusé (409) : l’absence existante est nommée sous le formulaire', async () => {
    const server = fakeTeachers([SOPHIE], { absences: [absence('2027-03-03', 0, '2027-03-14', 1440)] })
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)
    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    const form = inSheet().getByRole('form', { name: 'Nouvelle absence' })
    await typeDate(user, form, 'Jour', '10/03/2027')
    server.next = {
      status: 409,
      code: 'ABSENCE_CHEVAUCHEMENT',
      params: { absence_id: 1, start_date: '2027-03-03', start_minute: 0, end_date: '2027-03-14', end_minute: 1440 },
    }

    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    expect(await within(form).findByRole('alert')).toHaveProperty(
      'textContent',
      'Chevauche l’absence « 3–14 mars » de ce professeur.'.replace('’', "'"),
    )
  })

  it('à venir d’abord, passées repliées ; résumé de ligne : prochaine et nombre', async () => {
    fakeTeachers([SOPHIE], {
      absences: [
        absence('2001-01-02', 0, '2001-01-02', 1440, 1),
        absence('2099-05-01', 0, '2099-05-01', 1440, 2),
        absence('2099-03-25', 0, '2099-04-05', 1440, 3),
      ],
    })
    const user = userEvent.setup()
    renderPanel()

    expect(await screen.findByText('25 mars – 5 avril · 3 absences')).toBeTruthy()
    await openSheet(user)

    const chips = inSheet()
      .getAllByRole('button', { name: /^Modifier l'absence/ })
      .map((chip) => chip.textContent)
    expect(chips).toEqual(['25 mars – 5 avril', 'ven. 1 mai · journée', 'mar. 2 janvier · journée'])
    const past = inSheet().getByText('Passées (1)').closest('details')!
    expect(past.open).toBe(false)
    expect(within(past).getByRole('button', { name: /^Modifier l'absence/ }).textContent).toBe('mar. 2 janvier · journée')
  })

  it('modifier une absence depuis sa puce', async () => {
    const server = fakeTeachers([SOPHIE], { absences: [absence('2027-03-10', 540, '2027-03-10', 720)] })
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)

    await user.click(inSheet().getByRole('button', { name: "Modifier l'absence : mer. 10 mars · 9 h–12 h" }))
    const form = inSheet().getByRole('form', { name: "Modifier l'absence" })
    expect(within(form).getByRole('checkbox', { name: 'Journée entière' })).toHaveProperty('checked', false)
    expect(within(form).getByLabelText('Heure de début')).toHaveProperty('value', '09:00')
    expect(within(form).getByLabelText('Heure de fin')).toHaveProperty('value', '12:00')
    await user.click(within(form).getByRole('checkbox', { name: 'Journée entière' }))
    await user.click(within(form).getByRole('button', { name: 'Enregistrer' }))

    await waitFor(() =>
      expect(server.calls).toEqual([
        {
          method: 'PUT',
          path: `${TEACHERS}/1/absences/1`,
          body: { start_date: '2027-03-10', start_minute: 0, end_date: '2027-03-10', end_minute: 1440 },
        },
      ]),
    )
    expect(await inSheet().findByRole('button', { name: "Modifier l'absence : mer. 10 mars · journée" })).toBeTruthy()
  })

  it('supprimer (AlertDialog) puis Annuler : l’absence exacte est recréée avec le même id', async () => {
    const server = fakeTeachers([SOPHIE], { absences: [absence('2027-03-03', 780, '2027-03-14', 1440, 7)] })
    // jsdom ne lit pas `index.css` : le Toast y reste sous le `pointer-events: none` du Sheet modal.
    const user = userEvent.setup({ pointerEventsCheck: 0 })
    renderPanel()
    await openSheet(user)

    await user.click(inSheet().getByRole('button', { name: "Modifier l'absence : 3 mars 13 h – 14 mars" }))
    await user.click(inSheet().getByRole('button', { name: 'Supprimer' }))
    const confirm = await screen.findByRole('alertdialog', { name: "Supprimer l'absence « 3 mars 13 h – 14 mars » ?" })
    await user.click(within(confirm).getByRole('button', { name: 'Supprimer' }))

    await waitFor(() => expect(server.absences).toEqual([]))
    expect(await screen.findByText('Sophie M. : absence supprimée (3 mars 13 h – 14 mars).')).toBeTruthy()
    await user.click(await screen.findByRole('button', { name: 'Annuler' }))

    await waitFor(() =>
      expect(server.calls.at(-1)).toEqual({
        method: 'POST',
        path: `${TEACHERS}/1/absences/7/restore`,
        body: { start_date: '2027-03-03', start_minute: 780, end_date: '2027-03-14', end_minute: 1440 },
      }),
    )
    expect(server.absences).toEqual([absence('2027-03-03', 780, '2027-03-14', 1440, 7)])
    expect(await inSheet().findByRole('button', { name: "Modifier l'absence : 3 mars 13 h – 14 mars" })).toBeTruthy()
  })

  it('établissement réglé à 1 h : champs d’heure au pas de 3600 s', async () => {
    fakeTeachers([SOPHIE], { timeStep: 60 })
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)

    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    await user.click(inSheet().getByRole('checkbox', { name: 'Journée entière' }))

    expect(inSheet().getByLabelText('Heure de début').getAttribute('step')).toBe('3600')
    expect(inSheet().getByLabelText('Heure de fin').getAttribute('step')).toBe('3600')
  })

  it('professeur archivé : bouton « Absences » et Sheet ouvert', async () => {
    fakeTeachers([PAUL, { ...SOPHIE, archived: true }], {
      absences: [{ ...absence('2099-03-10', 0, '2099-03-10', 1440), teacher_id: 2 }],
    })
    const user = userEvent.setup()
    renderPanel()
    await openButton('Paul DURAND #1')

    await user.click(screen.getByRole('checkbox', { name: 'Afficher les archivés' }))
    await user.click(await openButton('Sophie MARTIN #2'))

    expect(await inSheet().findByRole('button', { name: "Modifier l'absence : mar. 10 mars · journée" })).toBeTruthy()
    expect(inSheet().getByRole('button', { name: '+ Absence' })).toBeTruthy()
  })
  it('format AAAA/MM/JJ : le champ attend « AAAA/MM/JJ » et la saisie est envoyée en ISO', async () => {
    const server = fakeTeachers([SOPHIE], { dateFormat: 'YYYY/MM/DD' })
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)
    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    const form = inSheet().getByRole('form', { name: 'Nouvelle absence' })

    expect(dateText(form, 'Jour')).toBe('AAAA/MM/JJ')
    expect(within(form).getByText('AAAA/MM/JJ', { selector: 'p' })).toBeTruthy()
    await typeDate(user, form, 'Jour', '2027/03/10')
    expect(dateText(form, 'Jour')).toBe('2027/03/10')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    await waitFor(() =>
      expect(server.calls.at(-1)?.body).toEqual({
        start_date: '2027-03-10',
        start_minute: 0,
        end_date: '2027-03-10',
        end_minute: 1440,
      }),
    )
  })

  it('format JJ/MM/AAAA : « 10/03/2027 » est envoyé « 2027-03-10 »', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)
    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    const form = inSheet().getByRole('form', { name: 'Nouvelle absence' })

    expect(dateText(form, 'Jour')).toBe('JJ/MM/AAAA')
    await typeDate(user, form, 'Jour', '10032027')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    await waitFor(() => expect(server.calls.at(-1)?.body).toMatchObject({ start_date: '2027-03-10', end_date: '2027-03-10' }))
  })

  it('modification : l’absence du 2027-03-10 s’affiche « 2027/03/10 » au format AAAA/MM/JJ', async () => {
    fakeTeachers([SOPHIE], { dateFormat: 'YYYY/MM/DD', absences: [absence('2027-03-10', 0, '2027-03-10', 1440)] })
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)

    await user.click(inSheet().getByRole('button', { name: "Modifier l'absence : mer. 10 mars · journée" }))
    const form = inSheet().getByRole('form', { name: "Modifier l'absence" })
    expect(dateText(form, 'Jour')).toBe('2027/03/10')
  })

  it('date incomplète à l’envoi : erreur sous le champ, aucun envoi', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)
    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    const form = inSheet().getByRole('form', { name: 'Nouvelle absence' })

    await typeDate(user, form, 'Jour', '10')
    await user.keyboard('{ArrowRight}2027')
    expect(dateText(form, 'Jour')).toBe('10/MM/2027')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    const message = 'Date incomplète ou inexistante : saisir une date au format JJ/MM/AAAA.'
    const error = await within(form).findByText(message)
    expect(dateGroup(form, 'Jour').getAttribute('aria-describedby')?.split(' ')).toContain(error.id)
    expect(dateGroup(form, 'Jour').getAttribute('aria-invalid')).toBe('true')
    expect(server.calls).toEqual([])
  })

  it('période avec « Au » incomplet : erreur sous « Au », aucun envoi', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)
    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    const form = inSheet().getByRole('form', { name: 'Nouvelle absence' })
    await user.click(within(form).getByRole('radio', { name: 'Une période' }))
    await typeDate(user, form, 'Du', '03/03/2027')
    // « Au » a suivi « Du » ; son jour est effacé.
    await user.click(within(dateGroup(form, 'Au')).getAllByRole('spinbutton')[0])
    await user.keyboard('{Backspace}')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    const group = dateGroup(form, 'Au')
    const message = 'Date incomplète ou inexistante : saisir une date au format JJ/MM/AAAA.'
    const error = within(group.parentElement!.parentElement!).getByText(message)
    expect(group.getAttribute('aria-invalid')).toBe('true')
    expect(group.getAttribute('aria-describedby')?.split(' ')).toContain(error.id)
    expect(dateGroup(form, 'Du').getAttribute('aria-invalid')).toBeNull()
    expect(server.calls).toEqual([])
  })

  it('refus 422 sur `end_date` : message sous le champ « Au »', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)
    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    const form = inSheet().getByRole('form', { name: 'Nouvelle absence' })
    await user.click(within(form).getByRole('radio', { name: 'Une période' }))
    await typeDate(user, form, 'Du', '03/03/2027')
    server.next = { code: 'ABSENCE_INVALIDE', params: { field: 'end_date' } }

    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    const group = dateGroup(form, 'Au')
    await waitFor(() => expect(group.getAttribute('aria-invalid')).toBe('true'))
    const error = within(group.parentElement!.parentElement!).getByRole('alert')
    expect(error.textContent).toBe('Le retour doit suivre le départ.')
    expect(group.getAttribute('aria-describedby')?.split(' ')).toContain(error.id)
    expect(dateGroup(form, 'Du').getAttribute('aria-invalid')).toBeNull()
    expect(server.calls.at(-1)?.body).toMatchObject({ start_date: '2027-03-03', end_date: '2027-03-03' })
  })

  it('date inexistante (31/02/2027) : erreur sous le champ, aucun envoi', async () => {
    const server = fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)
    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    const form = inSheet().getByRole('form', { name: 'Nouvelle absence' })

    await typeDate(user, form, 'Jour', '31/02/2027')
    expect(within(form).getByText('Date incomplète ou inexistante : saisir une date au format JJ/MM/AAAA.')).toBeTruthy()
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    expect(within(form).getAllByText('Date incomplète ou inexistante : saisir une date au format JJ/MM/AAAA.')).toHaveLength(1)
    expect(server.calls).toEqual([])
  })

  it('refus hors pas (1 h) : « Choisir une heure par pas de 1 h. » sous l’heure de début', async () => {
    const server = fakeTeachers([SOPHIE], { timeStep: 60 })
    const user = userEvent.setup()
    renderPanel()
    await openSheet(user)
    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    const form = inSheet().getByRole('form', { name: 'Nouvelle absence' })
    await typeDate(user, form, 'Jour', '10/03/2027')
    await user.click(within(form).getByRole('checkbox', { name: 'Journée entière' }))
    await user.type(within(form).getByLabelText('Heure de début'), '09:30')
    await user.type(within(form).getByLabelText('Heure de fin'), '12:00')
    server.next = { code: 'ABSENCE_INVALIDE', params: { field: 'start_minute', step_minutes: 60 } }

    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    const error = await within(form).findByText('Choisir une heure par pas de 1 h.')
    const startTime = within(form).getByLabelText('Heure de début')
    expect(startTime.getAttribute('aria-invalid')).toBe('true')
    expect(startTime.getAttribute('aria-describedby')).toBe(error.id)
  })

  it('après un ajout, le résumé de la ligne passe de « Aucune absence » à la prochaine et au nombre', async () => {
    fakeTeachers([SOPHIE])
    const user = userEvent.setup()
    renderPanel()
    expect(await screen.findByText('Aucune absence')).toBeTruthy()
    await openSheet(user)

    await user.click(inSheet().getByRole('button', { name: '+ Absence' }))
    const form = inSheet().getByRole('form', { name: 'Nouvelle absence' })
    await typeDate(user, form, 'Jour', '10/03/2027')
    await user.click(within(form).getByRole('button', { name: 'Ajouter' }))

    expect(await screen.findByText('mer. 10 mars · journée · 1 absence')).toBeTruthy()
    expect(screen.queryByText('Aucune absence')).toBeNull()
  })

  it('« Annuler » refusé (409) après fermeture du Sheet : Toast du refus', async () => {
    const server = fakeTeachers([SOPHIE], { absences: [absence('2027-03-10', 0, '2027-03-10', 1440, 4)] })
    // jsdom ne lit pas `index.css` : le Toast y reste sous le `pointer-events: none` du Sheet modal.
    const user = userEvent.setup({ pointerEventsCheck: 0 })
    renderPanel()
    await openSheet(user)
    await user.click(inSheet().getByRole('button', { name: "Modifier l'absence : mer. 10 mars · journée" }))
    await user.click(inSheet().getByRole('button', { name: 'Supprimer' }))
    const confirm = await screen.findByRole('alertdialog')
    await user.click(within(confirm).getByRole('button', { name: 'Supprimer' }))
    await waitFor(() => expect(server.absences).toEqual([]))

    await user.click(within(sheet()).getByRole('button', { name: 'Fermer' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    server.next = { status: 409, code: 'ANNULATION_IMPOSSIBLE', params: {} }
    await user.click(await screen.findByRole('button', { name: 'Annuler' }))

    expect(await screen.findByText('Annulation impossible : les données ont changé entre-temps.')).toBeTruthy()
    expect(server.calls.at(-1)?.path).toBe(`${TEACHERS}/1/absences/4/restore`)
  })

  describe('à venir et passées selon la date du jour', () => {
    beforeEach(() => {
      vi.useFakeTimers({ toFake: ['Date'] })
      vi.setSystemTime(new Date('2027-03-10T10:00:00'))
    })
    afterEach(() => {
      vi.useRealTimers()
    })

    it('absence en cours sous « À venir », absence finie hier sous « Passées »', async () => {
      fakeTeachers([SOPHIE], {
        absences: [
          absence('2027-03-08', 0, '2027-03-09', 1440, 1),
          absence('2027-03-10', 0, '2027-03-12', 1440, 2),
        ],
      })
      const user = userEvent.setup()
      renderPanel()
      await openSheet(user)

      const upcoming = inSheet().getByRole('region', { name: 'À venir' })
      expect(within(upcoming).getByRole('button', { name: /^Modifier l'absence/ }).textContent).toBe('10–12 mars')
      const past = inSheet().getByText('Passées (1)').closest('details')!
      expect(within(past).getByRole('button', { name: /^Modifier l'absence/ }).textContent).toBe('8–9 mars')
    })
  })
})
