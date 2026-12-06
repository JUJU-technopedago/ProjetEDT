import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { toast } from 'sonner'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { Toaster } from '@/components/ui/sonner'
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
type Call = { method: string; path: string; body: unknown }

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
const withName = (t: Teacher) => ({ ...t, display_name: shortName(t) })

/** Serveur simulé des professeurs de l'établissement 1. */
function fakeTeachers(initial: State[] = []) {
  const state = {
    teachers: initial.map((s, index) => ({ ...s, id: index + 1 })) as Teacher[],
    nextId: initial.length + 1,
    calls: [] as Call[],
    /** Refus imposé à la prochaine écriture, puis oublié. */
    next: null as null | { code: string; params: Record<string, unknown> },
  }
  const refuse = (code: string, params: Record<string, unknown> = {}) => json(422, { code, params, details: [] })

  vi.mocked(globalThis.fetch).mockImplementation(async (input) => {
    const request = input as Request
    const url = new URL(request.url)
    const path = url.pathname
    if (request.method === 'GET' && path === TEACHERS) {
      const all = url.searchParams.get('include_archived') === 'true'
      const sorted = state.teachers
        .filter((teacher) => all || !teacher.archived)
        .sort((a, b) => a.last_name.localeCompare(b.last_name, 'fr', { numeric: true }))
      return json(200, sorted.map(withName))
    }
    const body = request.method === 'POST' && /\/(archive|unarchive)$/.test(path) ? undefined : await request.json()
    state.calls.push({ method: request.method, path, body })
    const forced = state.next
    state.next = null
    if (forced) return refuse(forced.code, forced.params)
    const match = /^\/api\/establishments\/1\/teachers(?:\/(\d+))?(?:\/(restore|archive|unarchive))?$/.exec(path)
    const id = match?.[1] ? Number(match[1]) : undefined
    const action = match?.[2]
    const current = state.teachers.find((teacher) => teacher.id === id)
    if (request.method === 'POST' && path === TEACHERS) {
      const created = { ...(body as Omit<State, 'archived'>), archived: false, id: state.nextId++ }
      state.teachers.push(created)
      return json(201, withName(created))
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
