import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useId, useRef, useState, type FormEvent } from 'react'
import { Navigate, useNavigate, useSearchParams } from 'react-router'
import { api, isApiError } from '../../api/client'
import { t } from '../../i18n'
import { safeNext } from './next'
import { sessionQueryKey, useSession } from './session'

type Credentials = { username: string; password: string }

class LoginError extends Error {
  readonly code: string | null
  readonly params: Record<string, string | number>

  constructor(code: string | null, params: Record<string, unknown> = {}) {
    super(code ?? 'login')
    this.code = code
    this.params = Object.fromEntries(
      Object.entries(params).filter(
        (entry): entry is [string, string | number] =>
          typeof entry[1] === 'string' || typeof entry[1] === 'number',
      ),
    )
  }
}

function errorMessage(error: LoginError): string {
  if (error.code === 'IDENTIFIANTS_INCORRECTS' || error.code === 'TROP_DE_TENTATIVES') {
    return t(`codes.${error.code}`, error.params)
  }
  return t('app.auth.loginUnavailable')
}

/** Écran de connexion (UX-DR37) : identifiant, mot de passe, « Se connecter ». */
export function LoginPage() {
  const [searchParams] = useSearchParams()
  const session = useSession()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const passwordRef = useRef<HTMLInputElement>(null)
  const errorId = useId()

  const login = useMutation({
    mutationFn: async (credentials: Credentials) => {
      const { error, response } = await api.POST('/api/auth/login', { body: credentials })
      if (response.ok) return
      throw new LoginError(isApiError(error) ? error.code : null, isApiError(error) ? error.params : {})
    },
    meta: { ownErrorMessage: true },
    onSuccess: async () => {
      queryClient.removeQueries({ queryKey: sessionQueryKey })
      navigate(safeNext(searchParams.get('next')), { replace: true })
    },
    onError: () => {
      setPassword('')
      passwordRef.current?.focus()
    },
  })

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (login.isPending) return
    login.mutate({ username, password })
  }

  const error = login.error instanceof LoginError ? login.error : login.error ? new LoginError(null) : null

  // Déjà connecté : pas de formulaire, retour direct au chemin demandé.
  if (session.data && !login.isPending) {
    return <Navigate to={safeNext(searchParams.get('next'))} replace />
  }

  return (
    <main className="mx-auto flex max-w-sm flex-col gap-6 p-6 font-sans">
      <h1 className="text-2xl font-semibold">{t('app.title')}</h1>
      <form className="flex flex-col gap-4" onSubmit={handleSubmit} noValidate>
        <h2 className="text-base font-semibold">{t('app.auth.loginTitle')}</h2>
        <div className="flex flex-col gap-1">
          <label htmlFor="login-username" className="text-xs font-medium">
            {t('app.auth.username')}
          </label>
          <input
            id="login-username"
            name="username"
            autoComplete="username"
            required
            autoFocus
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            aria-describedby={error ? errorId : undefined}
            className="rounded border border-gray-400 px-2 py-1"
          />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor="login-password" className="text-xs font-medium">
            {t('app.auth.password')}
          </label>
          <input
            id="login-password"
            ref={passwordRef}
            name="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            aria-describedby={error ? errorId : undefined}
            aria-invalid={error?.code === 'IDENTIFIANTS_INCORRECTS' ? true : undefined}
            className="rounded border border-gray-400 px-2 py-1"
          />
        </div>
        <p id={errorId} role="alert" aria-live="assertive" className="min-h-5 text-sm text-red-700">
          {error ? errorMessage(error) : ''}
        </p>
        <button
          type="submit"
          disabled={login.isPending || !username || !password}
          className="rounded bg-teal-700 px-3 py-2 font-medium text-white disabled:opacity-60"
        >
          {login.isPending ? t('app.auth.submitting') : t('app.auth.submit')}
        </button>
      </form>
    </main>
  )
}
