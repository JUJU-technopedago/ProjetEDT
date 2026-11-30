import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { describe, expect, it } from 'vitest'
import { Toaster } from '@/components/ui/sonner'
import { createQueryClient } from '@/query-client'
import { apiError, mockApi, noContent, renderWithProviders } from '../../test/http'
import { LogoutButton } from './LogoutButton'

function renderLogout() {
  renderWithProviders(
    <>
      <Routes>
        <Route path="/" element={<LogoutButton />} />
        <Route path="/login" element={<p>page connexion</p>} />
      </Routes>
      <Toaster />
    </>,
    { queryClient: createQueryClient() },
  )
}

describe('LogoutButton', () => {
  it('204 : retour à la connexion', async () => {
    mockApi({ 'POST /api/auth/logout': noContent })
    renderLogout()

    await userEvent.setup().click(screen.getByRole('button', { name: 'Se déconnecter' }))

    expect(await screen.findByText('page connexion')).toBeTruthy()
  })

  it('échec : reste sur la page et affiche une erreur', async () => {
    mockApi({ 'POST /api/auth/logout': apiError(500, 'ERREUR_INTERNE') })
    renderLogout()

    await userEvent.setup().click(screen.getByRole('button', { name: 'Se déconnecter' }))

    expect((await screen.findByRole('alert')).textContent).toBe('Déconnexion impossible. Réessayer.')
    expect(screen.getByTestId('location').textContent).toBe('/')
    expect(screen.queryByText('page connexion')).toBeNull()
    // Message propre seulement : pas de Toast global d'enregistrement.
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(screen.queryByText('Enregistrement impossible. Réessayer.')).toBeNull()
  })
})
