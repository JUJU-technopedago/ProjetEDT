import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router'
import { ApiRequestError, api } from '@/api/client'
import { Button } from '@/components/ui/button'
import { t } from '@/i18n'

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
      if (!response.ok) throw new ApiRequestError(response.status)
    },
    meta: { ownErrorMessage: true },
    onSuccess: () => {
      queryClient.clear()
      navigate('/login', { replace: true })
    },
  })

  return (
    <div className="flex flex-col items-start gap-2">
      <Button
        variant="ghost"
        size="sm"
        className="-ml-3"
        onClick={() => logout.mutate()}
        disabled={logout.isPending}
      >
        {t('app.auth.logout')}
      </Button>
      {logout.isError && (
        <p role="alert" className="text-sm text-destructive">
          {t('app.auth.logoutFailed')}
        </p>
      )}
    </div>
  )
}
