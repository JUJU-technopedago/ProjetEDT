import { useMutation } from '@tanstack/react-query'
import { act, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { toast } from 'sonner'
import { afterEach, describe, expect, it } from 'vitest'
import { ApiRequestError, api } from '@/api/client'
import { Toaster } from '@/components/ui/sonner'
import { createQueryClient } from '@/query-client'
import { apiError, mockApi, renderWithProviders } from '@/test/http'

/** Formulaire factice : enregistre `name` par une mutation qui échoue selon `fail`. */
function SaveForm({ fail, ownErrorMessage }: { fail: () => Promise<never>; ownErrorMessage?: boolean }) {
  const [name, setName] = useState('')
  const save = useMutation({ mutationFn: fail, meta: { ownErrorMessage } })
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        save.mutate()
      }}
    >
      <label htmlFor="name">Nom</label>
      <input id="name" value={name} onChange={(e) => setName(e.target.value)} />
      <button type="submit">Enregistrer</button>
      {save.isError && <p>échec constaté</p>}
    </form>
  )
}

async function submitWith(fail: () => Promise<never>, ownErrorMessage?: boolean) {
  renderWithProviders(
    <>
      <SaveForm fail={fail} ownErrorMessage={ownErrorMessage} />
      <Toaster />
    </>,
    { queryClient: createQueryClient() },
  )
  const user = userEvent.setup()
  await user.type(screen.getByLabelText('Nom'), 'Salle B')
  await user.click(screen.getByRole('button', { name: 'Enregistrer' }))
  await screen.findByText('échec constaté')
  return user
}

/** Laisse à un éventuel Toast le temps d'apparaître. */
const settle = () => act(() => new Promise((resolve) => setTimeout(resolve, 50)))

describe("Toast global d'erreur d'enregistrement", () => {
  afterEach(() => {
    act(() => toast.dismiss())
  })

  it('échec réseau : Toast « Enregistrement impossible. Réessayer. », saisie intacte', async () => {
    await submitWith(() => Promise.reject(new TypeError('Failed to fetch')))

    expect(await screen.findByText('Enregistrement impossible. Réessayer.')).toBeTruthy()
    expect(screen.getByLabelText<HTMLInputElement>('Nom').value).toBe('Salle B')
  })

  it('5xx : Toast, saisie intacte', async () => {
    mockApi({ 'POST /api/auth/logout': apiError(500, 'ERREUR_INTERNE') })
    await submitWith(async () => {
      const { response } = await api.POST('/api/auth/logout')
      throw new ApiRequestError(response.status)
    })

    expect(await screen.findByText('Enregistrement impossible. Réessayer.')).toBeTruthy()
    expect(screen.getByLabelText<HTMLInputElement>('Nom').value).toBe('Salle B')
  })

  it('401 : redirection seule, pas de Toast', async () => {
    await submitWith(() => Promise.reject(new ApiRequestError(401)))
    await settle()

    expect(screen.queryByText('Enregistrement impossible. Réessayer.')).toBeNull()
    expect(screen.getByLabelText<HTMLInputElement>('Nom').value).toBe('Salle B')
  })

  it('409 (erreur métier avec son propre message) : pas de Toast', async () => {
    await submitWith(() => Promise.reject(new ApiRequestError(409)))
    await settle()

    expect(screen.queryByText('Enregistrement impossible. Réessayer.')).toBeNull()
  })

  it('meta ownErrorMessage et 500 : pas de Toast', async () => {
    await submitWith(() => Promise.reject(new ApiRequestError(500)), true)
    await settle()

    expect(screen.queryByText('Enregistrement impossible. Réessayer.')).toBeNull()
  })

  it('deux échecs : un seul Toast', async () => {
    let calls = 0
    const user = await submitWith(() => {
      calls += 1
      return Promise.reject(new ApiRequestError(503))
    })
    await screen.findByText('Enregistrement impossible. Réessayer.')

    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))
    await settle()

    expect(calls).toBe(2)
    expect(screen.getAllByText('Enregistrement impossible. Réessayer.')).toHaveLength(1)
  })
})
