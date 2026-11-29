import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router'
import { api } from '../../api/client'
import { t } from '../../i18n'

/**
 * « Se déconnecter » : ferme la session côté serveur puis revient à la connexion.
 * En cas d'échec, la session (cookie HttpOnly) reste valide : on reste sur la page.
 */
export function LogoutButton() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const logout = useMutation({
    mutationFn: async () => {
      const { response } = await api.POST('/api/auth/logout')
      if (!response.ok) throw new Error(`logout ${response.status}`)
    },
    onSuccess: () => {
      queryClient.clear()
      navigate('/login', { replace: true })
    },
  })

  return (
    <div className="flex items-center gap-3">
      {logout.isError && (
        <p role="alert" className="text-sm text-red-700">
          {t('app.auth.logoutFailed')}
        </p>
      )}
      <button
        type="button"
        onClick={() => logout.mutate()}
        disabled={logout.isPending}
        className="rounded border border-gray-400 px-3 py-1 font-medium disabled:opacity-60"
      >
        {t('app.auth.logout')}
      </button>
    </div>
  )
}
