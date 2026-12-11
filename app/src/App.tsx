import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import { Navigate, Outlet, Route, Routes, useLocation, useNavigate, useParams } from 'react-router'
import { isLoginPath, setEstablishmentNotFoundHandler, setUnauthenticatedHandler } from './api/client'
import { LoginPage } from './features/auth/LoginPage'
import { RequireSession } from './features/auth/RequireSession'
import { loginUrl } from './features/auth/next'
import { EstablishmentPage } from './features/establishment/EstablishmentPage'
import { ChooseEstablishmentPage } from './features/establishments/ChooseEstablishmentPage'
import { EstablishmentRedirect } from './features/establishments/EstablishmentRedirect'
import { EstablishmentScope } from './features/establishments/EstablishmentScope'
import { establishmentPath, establishmentsQueryKey } from './features/establishments/establishments'
import { MonthPage } from './features/months/MonthPage'
import { MonthsPage } from './features/months/MonthsPage'
import { NotFoundPage } from './features/shell/NotFoundPage'
import { StandalonePage } from './features/shell/StandalonePage'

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

/**
 * Branche le `404 ETABLISSEMENT_INTROUVABLE` de l'intercepteur sur le routeur : la liste
 * des établissements est oubliée (relue avant toute résolution), puis retour à `/`.
 */
function useEstablishmentNotFoundRedirect() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  useEffect(() => {
    setEstablishmentNotFoundHandler(() => {
      queryClient.removeQueries({ queryKey: establishmentsQueryKey })
      navigate('/', { replace: true })
    })
  }, [navigate, queryClient])
}

/** Route inconnue dans la coquille d'un établissement : retour à ses mois de planification. */
function EstablishmentNotFound() {
  const { establishmentId } = useParams()
  return <NotFoundPage backTo={establishmentPath(Number(establishmentId))} />
}

function App() {
  useUnauthenticatedRedirect()
  useEstablishmentNotFoundRedirect()
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/"
        element={
          <RequireSession>
            <Outlet />
          </RequireSession>
        }
      >
        {/* `/` et anciens liens : établissement résolu (dernier mémorisé, sinon le seul). */}
        <Route index element={<EstablishmentRedirect />} />
        <Route path="mois" element={<EstablishmentRedirect section="mois" />} />
        <Route path="etablissement" element={<EstablishmentRedirect section="etablissement" />} />
        <Route path="etablissements" element={<ChooseEstablishmentPage />} />
        <Route path="e/:establishmentId" element={<EstablishmentScope />}>
          <Route index element={<Navigate to="mois" replace />} />
          <Route path="mois" element={<MonthsPage />} />
          <Route path="mois/:month" element={<MonthPage />} />
          <Route path="etablissement" element={<EstablishmentPage />} />
          <Route path="*" element={<EstablishmentNotFound />} />
        </Route>
        <Route
          path="*"
          element={
            <StandalonePage>
              <NotFoundPage />
            </StandalonePage>
          }
        />
      </Route>
    </Routes>
  )
}

export default App
