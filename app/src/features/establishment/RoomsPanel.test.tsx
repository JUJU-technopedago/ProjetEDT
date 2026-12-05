import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { toast } from 'sonner'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { Toaster } from '@/components/ui/sonner'
import { json, newQueryClient, renderWithProviders } from '@/test/http'
import { tabsQueryKey } from './establishment-api'
import { RoomsPanel } from './RoomsPanel'

type Room = { id: number; name: string }
type Call = { method: string; path: string; body: unknown }

const ROOMS = '/api/establishments/1/rooms'

/** Serveur simulé des salles de l'établissement 1 (tri naturel, unicité sans casse). */
function fakeRooms(initial: string[] = []) {
  const state = {
    rooms: initial.map((name, index) => ({ id: index + 1, name })) as Room[],
    nextId: initial.length + 1,
    calls: [] as Call[],
    /** Réponse imposée à la prochaine écriture, puis oubliée. */
    next: null as null | { status: number; code: string } | 'network',
    /** GET laissé en attente (chargement). */
    hang: false,
    /** Écritures retenues jusqu'à sa résolution (enregistrement en cours). */
    gate: null as Promise<void> | null,
  }
  const sorted = () => [...state.rooms].sort((a, b) => a.name.localeCompare(b.name, 'fr', { numeric: true }))
  const refuse = (code: string, params: Record<string, unknown> = {}) => json(422, { code, params, details: [] })

  vi.mocked(globalThis.fetch).mockImplementation(async (input) => {
    const request = input as Request
    const path = new URL(request.url).pathname
    const body = request.method === 'GET' || request.method === 'DELETE' ? undefined : await request.json()
    if (request.method === 'GET' && path === ROOMS) {
      if (state.hang) return new Promise<Response>(() => {})
      return json(200, sorted())
    }
    state.calls.push({ method: request.method, path, body })
    if (state.gate) await state.gate
    const forced = state.next
    state.next = null
    if (forced === 'network') throw new TypeError('Failed to fetch')
    if (forced) return json(forced.status, { code: forced.code, params: {}, details: [] })
    const taken = (name: string, except?: number) =>
      state.rooms.some((r) => r.id !== except && r.name.toLowerCase() === name.trim().toLowerCase())
    const match = /^\/api\/establishments\/1\/rooms(?:\/(\d+))?(\/restore)?$/.exec(path)
    const roomId = match?.[1] ? Number(match[1]) : undefined
    if (request.method === 'POST' && path === ROOMS) {
      const name = (body as { name: string }).name.trim()
      if (!name) return refuse('NOM_SALLE_INVALIDE', { max_length: 40 })
      if (taken(name)) return refuse('NOM_SALLE_DEJA_UTILISE', { name })
      const room = { id: state.nextId++, name }
      state.rooms.push(room)
      return json(201, room)
    }
    if (request.method === 'PUT' && roomId) {
      const name = (body as { name: string }).name.trim()
      if (!name) return refuse('NOM_SALLE_INVALIDE', { max_length: 40 })
      if (taken(name, roomId)) return refuse('NOM_SALLE_DEJA_UTILISE', { name })
      state.rooms = state.rooms.map((r) => (r.id === roomId ? { id: roomId, name } : r))
      return json(200, { id: roomId, name })
    }
    if (request.method === 'DELETE' && roomId) {
      state.rooms = state.rooms.filter((r) => r.id !== roomId)
      return new Response(null, { status: 204 })
    }
    if (request.method === 'POST' && match?.[2] && roomId) {
      const { expected, previous } = body as { expected: { name: string } | null; previous: { name: string } | null }
      const current = state.rooms.find((r) => r.id === roomId)
      if ((current?.name ?? null) !== (expected?.name ?? null)) return refuse('ANNULATION_IMPOSSIBLE')
      state.rooms = state.rooms.filter((r) => r.id !== roomId)
      if (previous) state.rooms.push({ id: roomId, name: previous.name })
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
      <RoomsPanel establishmentId={1} />
      <Toaster />
    </>,
    { queryClient },
  )
  return { queryClient, invalidate }
}

const cell = (row: string) => screen.getByRole('textbox', { name: `Nom, ${row}` })
const newCell = () => screen.getByRole('textbox', { name: 'Nom, nouvelle ligne' })
const names = () => screen.queryAllByRole('textbox').map((input) => (input as HTMLInputElement).value)

beforeAll(() => {
  // jsdom n'implémente pas la capture du pointeur (glisser d'un Toast Sonner).
  Element.prototype.setPointerCapture ??= () => {}
  Element.prototype.releasePointerCapture ??= () => {}
  Element.prototype.hasPointerCapture ??= () => false
})

// Les Toasts vivent hors de React (Sonner) : aucun ne passe d'un test à l'autre.
afterEach(() => {
  toast.dismiss()
})

describe('onglet Salles', () => {
  it('chargement : lignes Skeleton et texte annoncé', async () => {
    const server = fakeRooms()
    server.hang = true
    renderPanel()

    const status = (await screen.findByText('Chargement des salles…')).closest('[role="status"]')
    expect(status?.getAttribute('aria-live')).toBe('polite')
    expect(status?.querySelectorAll('[data-slot="skeleton"]').length).toBeGreaterThan(0)
  })

  it('état vide : « Aucune salle. Ajouter une salle. » ouvre une ligne vide', async () => {
    fakeRooms()
    const user = userEvent.setup()
    renderPanel()

    expect(await screen.findByText('Aucune salle.')).toBeTruthy()
    await user.click(screen.getByRole('button', { name: 'Ajouter une salle.' }))

    expect(document.activeElement).toBe(newCell())
  })

  it('trois salles au clavier seul : Entrée enregistre et ouvre une ligne vide', async () => {
    const server = fakeRooms()
    const user = userEvent.setup()
    const { invalidate } = renderPanel()
    await user.click(await screen.findByRole('button', { name: 'Ajouter une salle.' }))

    await user.keyboard('Salle 1{Enter}')
    await waitFor(() => expect(document.activeElement).toBe(newCell()))
    expect(screen.getByText('✓ Enregistré').getAttribute('role')).toBe('status')
    await user.keyboard('Salle 2{Enter}')
    await waitFor(() => expect(cell('Salle 2')).toBeTruthy())
    await waitFor(() => expect(document.activeElement).toBe(newCell()))
    await user.keyboard('Salle 10{Enter}')
    await waitFor(() => expect(cell('Salle 10')).toBeTruthy())

    expect(server.calls.map((c) => c.body)).toEqual([{ name: 'Salle 1' }, { name: 'Salle 2' }, { name: 'Salle 10' }])
    // Ordre de saisie gardé, nouvelle ligne vide en bas.
    expect(names()).toEqual(['Salle 1', 'Salle 2', 'Salle 10', ''])
    expect(invalidate).toHaveBeenCalledWith({ queryKey: tabsQueryKey(1) })

    // Quitter la ligne vide jamais remplie : retirée, aucune requête.
    await user.tab()
    await user.tab()
    expect(screen.queryByRole('textbox', { name: 'Nom, nouvelle ligne' })).toBeNull()
    expect(server.calls).toHaveLength(3)
  })

  it('Tab passe à la cellule suivante ; quitter la ligne enregistre le renommage', async () => {
    const server = fakeRooms(['Salle 1', 'Salle 2'])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('textbox', { name: 'Nom, Salle 1' }))

    await user.clear(cell('Salle 1'))
    await user.keyboard('Atelier')
    await user.tab()
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Supprimer Salle 1' }))
    expect(server.calls).toEqual([])
    await user.tab()

    await waitFor(() => expect(server.calls).toEqual([{ method: 'PUT', path: `${ROOMS}/1`, body: { name: 'Atelier' } }]))
    // La ligne renommée garde sa place.
    await waitFor(() => expect(names()).toEqual(['Atelier', 'Salle 2']))
    expect(document.activeElement).toBe(cell('Salle 2'))
  })

  it('Échap : nom d’origine rétabli, aucune requête', async () => {
    const server = fakeRooms(['Salle 1'])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('textbox', { name: 'Nom, Salle 1' }))

    await user.keyboard('xyz{Escape}')
    expect(names()).toEqual(['Salle 1'])
    await user.tab()
    await user.tab()

    expect(server.calls).toEqual([])
  })

  it('Échap sur une ligne neuve : la ligne disparaît', async () => {
    const server = fakeRooms(['Salle 1'])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('button', { name: 'Ajouter une salle' }))

    await user.keyboard('Salle 2{Escape}')

    expect(names()).toEqual(['Salle 1'])
    expect(server.calls).toEqual([])
  })

  it('nom vide refusé : ligne gardée en édition, erreur sous la cellule', async () => {
    fakeRooms(['Salle 1'])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('button', { name: 'Ajouter une salle' }))

    await user.keyboard('  {Enter}')

    const error = await screen.findByRole('alert')
    expect(error.textContent).toBe('Le nom de la salle doit compter entre 1 et 40 caractères.')
    const input = newCell()
    expect(input.getAttribute('aria-invalid')).toBe('true')
    expect(input.getAttribute('aria-describedby')).toBe(error.id)
    expect((input as HTMLInputElement).value).toBe('  ')
    expect(document.activeElement).toBe(input)
  })

  it('doublon refusé : erreur sous la cellule, saisie conservée', async () => {
    fakeRooms(['Salle 1'])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('button', { name: 'Ajouter une salle' }))

    await user.keyboard('salle 1{Enter}')

    expect((await screen.findByRole('alert')).textContent).toBe('Une salle porte déjà ce nom.')
    expect((newCell() as HTMLInputElement).value).toBe('salle 1')
  })

  it('erreur réseau : Toast « Enregistrement impossible. Réessayer. », saisie conservée', async () => {
    const server = fakeRooms(['Salle 1'])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('textbox', { name: 'Nom, Salle 1' }))
    server.next = 'network'

    await user.keyboard('X{Enter}')

    expect(await screen.findByText('Enregistrement impossible. Réessayer.')).toBeTruthy()
    expect(names()).toEqual(['Salle 1X'])
  })

  it('Annuler un ajout : restore demandé au serveur, la salle disparaît', async () => {
    const server = fakeRooms()
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('button', { name: 'Ajouter une salle.' }))
    await user.keyboard('Salle 1{Enter}')
    await screen.findByText('Salle Salle 1 ajoutée.')

    await user.click(screen.getByRole('button', { name: 'Annuler' }))

    await waitFor(() =>
      expect(server.calls.at(-1)).toEqual({
        method: 'POST',
        path: `${ROOMS}/1/restore`,
        body: { expected: { name: 'Salle 1' }, previous: null },
      }),
    )
    await waitFor(() => expect(screen.queryByRole('textbox', { name: 'Nom, Salle 1' })).toBeNull())
  })

  it('Annuler un renommage refusé : libellé du refus en Toast', async () => {
    const server = fakeRooms(['Salle 1'])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('textbox', { name: 'Nom, Salle 1' }))
    await user.clear(cell('Salle 1'))
    await user.keyboard('A{Enter}')
    await screen.findByText('Salle Salle 1 renommée en A.')
    // Renommée ailleurs entre-temps.
    server.rooms = [{ id: 1, name: 'B' }]

    await user.click(screen.getByRole('button', { name: 'Annuler' }))

    expect(await screen.findByText('Annulation impossible : les données ont changé entre-temps.')).toBeTruthy()
    expect(server.calls.at(-1)?.body).toEqual({ expected: { name: 'A' }, previous: { name: 'Salle 1' } })
  })

  it('suppression confirmée puis annulée : recréée avec le même id', async () => {
    const server = fakeRooms(['Salle 1', 'Salle 2', 'Salle 3'])
    const user = userEvent.setup()
    renderPanel()

    await user.click(await screen.findByRole('button', { name: 'Supprimer Salle 3' }))
    const dialog = await screen.findByRole('alertdialog', { name: 'Supprimer la salle Salle 3 ?' })
    await user.click(within(dialog).getByRole('button', { name: 'Supprimer' }))

    await waitFor(() => expect(server.calls).toEqual([{ method: 'DELETE', path: `${ROOMS}/3`, body: undefined }]))
    await waitFor(() => expect(names()).toEqual(['Salle 1', 'Salle 2']))
    await screen.findByText('Salle Salle 3 supprimée.')

    await user.click(screen.getByRole('button', { name: 'Annuler' }))

    await waitFor(() =>
      expect(server.calls.at(-1)).toEqual({
        method: 'POST',
        path: `${ROOMS}/3/restore`,
        body: { expected: null, previous: { name: 'Salle 3' } },
      }),
    )
    await waitFor(() => expect(names()).toEqual(['Salle 1', 'Salle 2', 'Salle 3']))
  })

  it('suppression abandonnée : aucune requête', async () => {
    const server = fakeRooms(['Salle 1'])
    const user = userEvent.setup()
    renderPanel()

    await user.click(await screen.findByRole('button', { name: 'Supprimer Salle 1' }))
    const dialog = await screen.findByRole('alertdialog')
    await user.click(within(dialog).getByRole('button', { name: 'Garder la salle' }))

    await waitFor(() => expect(screen.queryByRole('alertdialog')).toBeNull())
    expect(server.calls).toEqual([])
    expect(names()).toEqual(['Salle 1'])
  })

  it('renommage d’une salle disparue (404) : Toast du code, ligne revenue à la valeur du serveur', async () => {
    const server = fakeRooms(['Salle 1'])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('textbox', { name: 'Nom, Salle 1' }))
    server.next = { status: 404, code: 'RESSOURCE_INTROUVABLE' }

    await user.keyboard('X{Enter}')

    expect(await screen.findByText('La ressource demandée est introuvable.')).toBeTruthy()
    await waitFor(() => expect(names()).toEqual(['Salle 1']))
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('renommage revenu inchangé (espace final) : ni Toast ni « Annuler »', async () => {
    const server = fakeRooms(['Salle 1'])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('textbox', { name: 'Nom, Salle 1' }))

    await user.keyboard(' {Enter}')

    await waitFor(() => expect(server.calls).toHaveLength(1))
    await screen.findByText('✓ Enregistré')
    expect(screen.queryByText(/renommée/)).toBeNull()
    expect(screen.queryByRole('button', { name: 'Annuler' })).toBeNull()
  })

  it('supprimer une ligne en cours de saisie : seul le DELETE part', async () => {
    const server = fakeRooms(['Salle 1', 'Salle 2'])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('textbox', { name: 'Nom, Salle 1' }))
    await user.keyboard('X')

    await user.click(screen.getByRole('button', { name: 'Supprimer Salle 1' }))
    const dialog = await screen.findByRole('alertdialog', { name: 'Supprimer la salle Salle 1 ?' })
    await user.click(within(dialog).getByRole('button', { name: 'Supprimer' }))

    await waitFor(() => expect(names()).toEqual(['Salle 2']))
    expect(server.calls).toEqual([{ method: 'DELETE', path: `${ROOMS}/1`, body: undefined }])
  })

  it('ligne refusée quittée par un clic ailleurs : le focus ne revient pas', async () => {
    fakeRooms(['Salle 1'])
    const user = userEvent.setup()
    renderPanel()
    await user.click(await screen.findByRole('button', { name: 'Ajouter une salle' }))
    await user.keyboard('  ')

    await user.click(document.body)

    expect(await screen.findByRole('alert')).toBeTruthy()
    expect(document.activeElement).not.toBe(newCell())
  })

  it('texte tapé pendant un ajout en cours : gardé dans la ligne neuve suivante', async () => {
    const server = fakeRooms()
    const user = userEvent.setup()
    let release = () => {}
    server.gate = new Promise((resolve) => {
      release = resolve
    })
    renderPanel()
    await user.click(await screen.findByRole('button', { name: 'Ajouter une salle.' }))

    await user.keyboard('Salle 1{Enter}')
    await waitFor(() => expect(server.calls).toHaveLength(1))
    await user.keyboard('Salle 2')
    server.gate = null
    release()

    await waitFor(() => expect(names()).toEqual(['Salle 1', 'Salle 2']))
    expect(document.activeElement).toBe(newCell())
    expect(server.calls.map((c) => c.body)).toEqual([{ name: 'Salle 1' }])
  })
})
