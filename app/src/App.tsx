import { useEffect, useState } from 'react'
import { api } from './api/client'
import { t } from './i18n'

type HealthState = 'checking' | 'ok' | 'unavailable'

function App() {
  const [health, setHealth] = useState<HealthState>('checking')

  useEffect(() => {
    let active = true
    api
      .GET('/api/health')
      .then(({ data }) => {
        if (active) setHealth(data?.status === 'ok' ? 'ok' : 'unavailable')
      })
      .catch(() => {
        if (active) setHealth('unavailable')
      })
    return () => {
      active = false
    }
  }, [])

  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-4 p-6 font-sans">
      <h1 className="text-2xl font-semibold">{t('app.title')}</h1>
      <p>
        <span className="font-medium">{t('app.health.label')}</span>
        <span role="status" aria-live="polite" data-health={health}>
          {t(`app.health.${health}`)}
        </span>
      </p>
    </main>
  )
}

export default App
