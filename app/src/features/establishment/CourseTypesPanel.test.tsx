import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { toast } from 'sonner'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { Toaster } from '@/components/ui/sonner'
import { json, newQueryClient, renderWithProviders } from '@/test/http'
import { CourseTypesPanel } from './CourseTypesPanel'
import { numberOf } from './input'
import { tabsQueryKey } from './establishment-api'

type State = {
  name: string
  weekdays: number[]
  start_minute: number
  end_minute: number
  session_weeks: number
  planned_minutes: number
}
type CourseType = State & { id: number }
type Call = { method: string; path: string; body: unknown }

const TYPES = '/api/establishments/1/course-types'

const INTENSIF: State = {
  name: 'Intensif matin',
  weekdays: [1, 2, 3, 4, 5],
  start_minute: 540,
  end_minute: 720,
  session_weeks: 4,
  planned_minutes: 3600,
}
const SOIR: State = {
  name: 'Soir',
  weekdays: [2, 4],
  start_minute: 1080,
  end_minute: 1200,
  session_weeks: 4,
  planned_minutes: 1200,
}

/** Cohérence telle que le serveur la calcule (simulation de test). */
function coherenceOf(s: Omit<State, 'name'>) {
  const possible = s.weekdays.length * (s.end_minute - s.start_minute) * s.session_weeks
  return possible === s.planned_minutes
    ? { code: 'COHERENCE_OK', params: { planned_minutes: s.planned_minutes } }
    : { code: 'VOLUME_INCOHERENT', params: { planned_minutes: s.planned_minutes, possible_minutes: possible } }
}

const withCoherence = (c: CourseType) => ({ ...c, coherence: coherenceOf(c) })

/** Serveur simulé des types de cours de l'établissement 1. */
function fakeCourseTypes(initial: State[] = []) {
  const state = {
    types: initial.map((s, index) => ({ ...s, id: index + 1 })) as CourseType[],
    nextId: initial.length + 1,
    /** Écritures seulement (la cohérence en direct est comptée à part). */
    calls: [] as Call[],
    coherenceCalls: [] as unknown[],
    /** Refus imposé à la prochaine écriture, puis oublié. */
    next: null as null | { code: string; params: Record<string, unknown> },
  }
  const refuse = (code: string, params: Record<string, unknown> = {}) => json(422, { code, params, details: [] })

  vi.mocked(globalThis.fetch).mockImplementation(async (input) => {
    const request = input as Request
    const path = new URL(request.url).pathname
    const body = request.method === 'GET' || request.method === 'DELETE' ? undefined : await request.json()
    if (request.method === 'GET' && path === TYPES) {
      const sorted = [...state.types].sort((a, b) => a.name.localeCompare(b.name, 'fr', { numeric: true }))
      return json(200, sorted.map(withCoherence))
    }
    if (request.method === 'POST' && path === `${TYPES}/coherence`) {
      state.coherenceCalls.push(body)
      const draft = body as Partial<Omit<State, 'name'>>
      const complete =
        draft.weekdays?.length &&
        [draft.start_minute, draft.end_minute, draft.session_weeks, draft.planned_minutes].every(
          (value) => typeof value === 'number',
        ) &&
        draft.end_minute! > draft.start_minute!
      return json(200, { coherence: complete ? coherenceOf(draft as Omit<State, 'name'>) : null })
    }
    state.calls.push({ method: request.method, path, body })
    const forced = state.next
    state.next = null
    if (forced) return refuse(forced.code, forced.params)
    const match = /^\/api\/establishments\/1\/course-types(?:\/(\d+))?(\/restore)?$/.exec(path)
    const id = match?.[1] ? Number(match[1]) : undefined
    const taken = (name: string, except?: number) =>
      state.types.some((c) => c.id !== except && c.name.toLowerCase() === name.trim().toLowerCase())
    if (request.method === 'POST' && path === TYPES) {
      const input = body as State
      if (taken(input.name)) return refuse('NOM_TYPE_COURS_DEJA_UTILISE', { field: 'name', name: input.name })
      const created = { ...input, name: input.name.trim(), id: state.nextId++ }
      state.types.push(created)
      return json(201, withCoherence(created))
    }
    if (request.method === 'PUT' && id && !match?.[2]) {
      const updated = { ...(body as State), id }
      state.types = state.types.map((c) => (c.id === id ? updated : c))
      return json(200, withCoherence(updated))
    }
    if (request.method === 'DELETE' && id) {
      state.types = state.types.filter((c) => c.id !== id)
      return new Response(null, { status: 204 })
    }
    if (request.method === 'POST' && match?.[2] && id) {
      const { expected, previous } = body as { expected: State | null; previous: State | null }
      const current = state.types.find((c) => c.id === id)
      const now = current ? JSON.stringify({ ...current, id: undefined }) : null
      if (now !== (expected ? JSON.stringify({ ...expected, id: undefined }) : null)) return refuse('ANNULATION_IMPOSSIBLE')
      state.types = state.types.filter((c) => c.id !== id)
      if (previous) state.types.push({ ...previous, id })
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
      <CourseTypesPanel establishmentId={1} />
      <Toaster />
    </>,
    { queryClient },
  )
  return { invalidate }
}

const field = (column: string, row: string) => screen.getByRole('textbox', { name: `${column}, ${row}` })
const days = (row: string) => screen.getByRole('toolbar', { name: `Jours, ${row}` })
const day = (row: string, name: string) => within(days(row)).getByRole('button', { name })
const time = (column: 'Début' | 'Fin', row: string) =>
  screen.getByLabelText(`${column}, ${row}`, { selector: 'input' }) as HTMLInputElement

beforeAll(() => {
  // jsdom n'implémente pas la capture du pointeur (glisser d'un Toast Sonner).
  Element.prototype.setPointerCapture ??= () => {}
  Element.prototype.releasePointerCapture ??= () => {}
  Element.prototype.hasPointerCapture ??= () => false
})

afterEach(() => {
  toast.dismiss()
})

describe('onglet Types de cours', () => {
  it('état vide : « Aucun type de cours. Ajouter un type de cours. »', async () => {
    fakeCourseTypes()
    const user = userEvent.setup()
    renderPanel()

    expect(await screen.findByText('Aucun type de cours.')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Ajouter un type de cours.' }))

    expect(document.activeElement).toBe(field('Nom', 'nouvelle ligne'))
  })

  it('« Intensif matin » saisi au clavier seul : enregistré, « ✓ 60 h possibles »', async () => {
    const server = fakeCourseTypes()
    const user = userEvent.setup()
    const { invalidate } = renderPanel()
    await user.click(await screen.findByRole('button', { name: 'Ajouter un type de cours.' }))

    await user.keyboard('Intensif matin')
    await user.tab()
    // Un seul arrêt de tabulation pour les jours : lundi, puis flèches et Espace.
    expect(document.activeElement).toBe(day('nouvelle ligne', 'lundi'))
    await user.keyboard(' {ArrowRight} {ArrowRight} {ArrowRight} {ArrowRight} ')
    expect(day('nouvelle ligne', 'vendredi').getAttribute('aria-pressed')).toBe('true')
    expect(day('nouvelle ligne', 'samedi').getAttribute('aria-pressed')).toBe('false')
    await user.tab()
    expect(document.activeElement).toBe(time('Début', 'nouvelle ligne'))
    await user.keyboard('09:00')
    await user.tab()
    await user.keyboard('12:00')
    await user.tab()
    await user.keyboard('4')
    await user.tab()
    await user.keyboard('60{Enter}')

    await waitFor(() =>
      expect(server.calls).toEqual([{ method: 'POST', path: TYPES, body: INTENSIF }]),
    )
    expect(await screen.findByText('✓ 60 h possibles')).toBeTruthy()
    expect(screen.getByText('✓ Enregistré').getAttribute('role')).toBe('status')
    await waitFor(() => expect(document.activeElement).toBe(field('Nom', 'nouvelle ligne')))
    expect(invalidate).toHaveBeenCalledWith({ queryKey: tabsQueryKey(1) })
  })

  it('jours : noms accessibles « lundi »… et bascule au clavier (Espace)', async () => {
    fakeCourseTypes([INTENSIF])
    const user = userEvent.setup()
    renderPanel()
    await screen.findByRole('toolbar', { name: 'Jours, Intensif matin' })

    const names = within(days('Intensif matin'))
      .getAllByRole('button')
      .map((button) => button.getAttribute('aria-label'))
    expect(names).toEqual(['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi'])
    expect(day('Intensif matin', 'samedi').getAttribute('aria-pressed')).toBe('false')

    day('Intensif matin', 'lundi').focus()
    await user.keyboard('{ArrowLeft} ')

    expect(document.activeElement).toBe(day('Intensif matin', 'samedi'))
    expect(day('Intensif matin', 'samedi').getAttribute('aria-pressed')).toBe('true')
  })

  it('aucun jour : erreur sous Jours, ligne gardée en édition', async () => {
    const server = fakeCourseTypes([INTENSIF])
    const user = userEvent.setup()
    renderPanel()
    await screen.findByRole('toolbar', { name: 'Jours, Intensif matin' })
    day('Intensif matin', 'lundi').focus()
    server.next = { code: 'JOURS_COURS_VIDE', params: { field: 'weekdays' } }

    await user.keyboard(' {Enter}')

    const error = await screen.findByRole('alert')
    expect(error.textContent).toBe('Choisir au moins un jour.')
    expect(days('Intensif matin').getAttribute('aria-describedby')).toBe(error.id)
    expect(days('Intensif matin').getAttribute('aria-invalid')).toBe('true')
    expect(day('Intensif matin', 'lundi').getAttribute('aria-pressed')).toBe('false')
    expect(document.activeElement).toBe(day('Intensif matin', 'lundi'))
  })

  it('fin avant le début : erreur sous Fin', async () => {
    const server = fakeCourseTypes([INTENSIF])
    const user = userEvent.setup()
    renderPanel()
    await screen.findByRole('textbox', { name: 'Nom, Intensif matin' })
    const end = time('Fin', 'Intensif matin')
    await user.clear(end)
    await user.type(end, '08:00')
    server.next = { code: 'HORAIRE_COURS_INVALIDE', params: { field: 'end_minute' } }

    await user.keyboard('{Enter}')

    const error = await screen.findByRole('alert')
    expect(error.textContent).toBe('Saisir une heure de début, puis une heure de fin qui la suit.')
    expect(time('Fin', 'Intensif matin').getAttribute('aria-describedby')).toBe(error.id)
    expect(field('Nom', 'Intensif matin').getAttribute('aria-invalid')).toBeNull()
    expect(document.activeElement).toBe(time('Fin', 'Intensif matin'))
    expect(server.calls[0].body).toEqual({ ...INTENSIF, end_minute: 480 })
  })

  it('volume en heures décimales : envoyé en minutes', async () => {
    const server = fakeCourseTypes([SOIR])
    const user = userEvent.setup()
    renderPanel()
    const volume = await screen.findByRole('textbox', { name: 'Volume par groupe (heures), Soir' })
    expect((volume as HTMLInputElement).value).toBe('20')

    await user.clear(volume)
    await user.keyboard('16,5{Enter}')

    await waitFor(() => expect(server.calls).toHaveLength(1))
    expect(server.calls[0].body).toEqual({ ...SOIR, planned_minutes: 990 })
  })

  it('avertissement non bloquant affiché pour un type incohérent', async () => {
    fakeCourseTypes([SOIR])
    renderPanel()

    expect(await screen.findByText('20 h prévues, horaires : 16 h')).toBeTruthy()
  })

  it('cohérence en direct : recalculée par le serveur après le délai, sans écriture', async () => {
    const server = fakeCourseTypes([INTENSIF])
    const user = userEvent.setup()
    renderPanel()
    expect(await screen.findByText('✓ 60 h possibles')).toBeTruthy()
    const end = time('Fin', 'Intensif matin')

    await user.clear(end)
    await user.type(end, '11:45')

    expect(await screen.findByText('60 h prévues, horaires : 55 h')).toBeTruthy()
    expect(server.coherenceCalls.at(-1)).toEqual({
      weekdays: [1, 2, 3, 4, 5],
      start_minute: 540,
      end_minute: 705,
      session_weeks: 4,
      planned_minutes: 3600,
    })
    expect(server.calls).toEqual([])
  })

  it('pendant le délai : résultat précédent gardé mais marqué en attente, puis remplacé', async () => {
    fakeCourseTypes([INTENSIF])
    const user = userEvent.setup()
    renderPanel()
    const current = await screen.findByText('✓ 60 h possibles')
    expect(current.closest('[aria-busy]')).toBeNull()
    const weeks = screen.getByRole('textbox', { name: 'Durée de session (semaines), Intensif matin' })

    await user.clear(weeks)
    await user.keyboard('5')

    // Juste après la saisie : l'ancien texte reste, grisé et `aria-busy`.
    const previous = screen.getByText('✓ 60 h possibles')
    expect(previous.closest('[aria-busy="true"]')).not.toBeNull()
    expect(previous.closest('[aria-busy="true"]')?.className).toContain('text-muted-foreground')

    const next = await screen.findByText('60 h prévues, horaires : 75 h')
    expect(next.closest('[aria-busy]')).toBeNull()
    expect(screen.queryByText('✓ 60 h possibles')).toBeNull()
  })

  it.each([
    ['60', 60],
    [' 16,5 ', 16.5],
    ['16.5', 16.5],
    ['', null],
    ['0x10', null],
    ['1e2', null],
    ['1,5,2', null],
    ['-3', null],
    ['abc', null],
  ])('nombre saisi %j → %j', (text, expected) => {
    expect(numberOf(text)).toBe(expected)
  })

  it('brouillon incomplet : colonne Cohérence vide', async () => {
    fakeCourseTypes([INTENSIF])
    const user = userEvent.setup()
    renderPanel()
    await screen.findByText('✓ 60 h possibles')

    await user.clear(screen.getByRole('textbox', { name: 'Durée de session (semaines), Intensif matin' }))

    await waitFor(() => expect(screen.queryByText(/possibles|prévues/)).toBeNull())
  })

  it('Annuler une modification : état complet précédent demandé au serveur', async () => {
    const server = fakeCourseTypes([INTENSIF])
    const user = userEvent.setup()
    renderPanel()
    const weeks = await screen.findByRole('textbox', { name: 'Durée de session (semaines), Intensif matin' })
    await user.clear(weeks)
    await user.keyboard('5{Enter}')
    await screen.findByText('Type de cours Intensif matin modifié.')

    await user.click(screen.getByRole('button', { name: 'Annuler' }))

    await waitFor(() =>
      expect(server.calls.at(-1)).toEqual({
        method: 'POST',
        path: `${TYPES}/1/restore`,
        body: { expected: { ...INTENSIF, session_weeks: 5 }, previous: INTENSIF },
      }),
    )
    await waitFor(() =>
      expect(
        (screen.getByRole('textbox', { name: 'Durée de session (semaines), Intensif matin' }) as HTMLInputElement).value,
      ).toBe('4'),
    )
  })

  it('Annuler refusé : libellé du refus en Toast', async () => {
    const server = fakeCourseTypes([INTENSIF])
    const user = userEvent.setup()
    renderPanel()
    const weeks = await screen.findByRole('textbox', { name: 'Durée de session (semaines), Intensif matin' })
    await user.clear(weeks)
    await user.keyboard('5{Enter}')
    await screen.findByText('Type de cours Intensif matin modifié.')
    // Modifié ailleurs entre-temps.
    server.types = [{ ...INTENSIF, session_weeks: 6, id: 1 }]

    await user.click(screen.getByRole('button', { name: 'Annuler' }))

    expect(await screen.findByText('Annulation impossible : les données ont changé entre-temps.')).toBeTruthy()
  })

  it('suppression confirmée puis annulée : recréé avec tous ses champs', async () => {
    const server = fakeCourseTypes([INTENSIF, SOIR])
    const user = userEvent.setup()
    renderPanel()

    await user.click(await screen.findByRole('button', { name: 'Supprimer Soir' }))
    const dialog = await screen.findByRole('alertdialog', { name: 'Supprimer le type de cours Soir ?' })
    await user.click(within(dialog).getByRole('button', { name: 'Supprimer' }))

    await waitFor(() => expect(server.calls).toEqual([{ method: 'DELETE', path: `${TYPES}/2`, body: undefined }]))
    await waitFor(() => expect(screen.queryByRole('toolbar', { name: 'Jours, Soir' })).toBeNull())
    await screen.findByText('Type de cours Soir supprimé.')

    await user.click(screen.getByRole('button', { name: 'Annuler' }))

    await waitFor(() =>
      expect(server.calls.at(-1)).toEqual({
        method: 'POST',
        path: `${TYPES}/2/restore`,
        body: { expected: null, previous: SOIR },
      }),
    )
    expect(await screen.findByRole('toolbar', { name: 'Jours, Soir' })).toBeTruthy()
  })

  it('doublon : erreur sous Nom', async () => {
    fakeCourseTypes([INTENSIF])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('button', { name: 'Ajouter un type de cours' }))

    await user.keyboard('intensif MATIN{Enter}')

    const error = await screen.findByRole('alert')
    expect(error.textContent).toBe('Un type de cours porte déjà ce nom.')
    expect(field('Nom', 'nouvelle ligne').getAttribute('aria-describedby')).toBe(error.id)
  })
})
