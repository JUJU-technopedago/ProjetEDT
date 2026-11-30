import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import { Navigate, Route, Routes, useLocation, useNavigate } from 'react-router'
import { isLoginPath, setUnauthenticatedHandler } from './api/client'
import { LoginPage } from './features/auth/LoginPage'
import { RequireSession } from './features/auth/RequireSession'
import { loginUrl } from './features/auth/next'
import { EstablishmentPage } from './features/establishment/EstablishmentPage'
import { MonthsPage } from './features/months/MonthsPage'
import { AppLayout } from './features/shell/AppLayout'
import { NotFoundPage } from './features/shell/NotFoundPage'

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
        path="/"
        element={
          <RequireSession>
            <AppLayout />
          </RequireSession>
        }
      >
        <Route index element={<Navigate to="/mois" replace />} />
        <Route path="mois" element={<MonthsPage />} />
        <Route path="etablissement" element={<EstablishmentPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}

export default App
