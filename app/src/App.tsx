import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import { Route, Routes, useLocation, useNavigate } from 'react-router'
import { api, isLoginPath, setUnauthenticatedHandler } from './api/client'
import { LoginPage } from './features/auth/LoginPage'
import { LogoutButton } from './features/auth/LogoutButton'
import { RequireSession } from './features/auth/RequireSession'
import { loginUrl } from './features/auth/next'
import { useSession } from './features/auth/session'
import { t } from './i18n'

type HealthState = 'checking' | 'ok' | 'unavailable'

/** Page d'accueil protégée (la coquille arrive avec la story 1.3). */
function HomePage() {
  const session = useSession()
  const health = useQuery({
    queryKey: ['health'],
    queryFn: async () => {
      const { data } = await api.GET('/api/health')
      return data?.status === 'ok'
    },
    retry: false,
  })
  const state: HealthState = health.isPending ? 'checking' : health.data ? 'ok' : 'unavailable'

  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-4 p-6 font-sans">
      <div className="flex items-center justify-between gap-4">
        <h1 className="text-2xl font-semibold">{t('app.title')}</h1>
        <LogoutButton />
      </div>
      {session.data && <p>{t('app.auth.signedInAs', { username: session.data.username })}</p>}
      <p>
        <span className="font-medium">{t('app.health.label')}</span>
        <span role="status" aria-live="polite" data-health={state}>
          {t(`app.health.${state}`)}
        </span>
      </p>
    </main>
  )
}

/** Branche la redirection 401 de l'intercepteur sur le routeur. */
function useUnauthenticatedRedirect() {
  const navigate = useNavigate()
  const location = useLocation()
  const queryClient = useQueryClient()
  // Position courante du routeur, lue au moment du 401 (sans réinstaller le gestionnaire).
  const here = useRef(location)
  useEffect(() => {
    here.current = location
  }, [location])
  useEffect(() => {
    setUnauthenticatedHandler(() => {
      const { pathname, search, hash } = here.current
      if (isLoginPath(pathname)) return
      queryClient.clear()
      navigate(loginUrl(`${pathname}${search}${hash}`), { replace: true })
    })
  }, [navigate, queryClient])
}

function App() {
  useUnauthenticatedRedirect()
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="*"
        element={
          <RequireSession>
            <HomePage />
          </RequireSession>
        }
      />
    </Routes>
  )
}

export default App
