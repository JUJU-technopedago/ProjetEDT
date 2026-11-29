import { useQuery } from '@tanstack/react-query'
import { api } from '../../api/client'

export const sessionQueryKey = ['auth', 'session'] as const

/** Session en cours (`GET /api/auth/session`). */
export function useSession() {
  return useQuery({
    queryKey: sessionQueryKey,
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/auth/session')
      if (data) return data
      throw new SessionError(response.status, error)
    },
    retry: false,
    staleTime: 60_000,
  })
}

export class SessionError extends Error {
  readonly status: number
  readonly body: unknown

  constructor(status: number, body: unknown) {
    super(`session ${status}`)
    this.status = status
    this.body = body
  }
}
