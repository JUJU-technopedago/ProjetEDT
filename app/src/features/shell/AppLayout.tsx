import type { MouseEvent } from 'react'
import { Link, NavLink, Outlet } from 'react-router'
import { LogoutButton } from '@/features/auth/LogoutButton'
import { useSession } from '@/features/auth/session'
import { t } from '@/i18n'
import { cn } from '@/lib/utils'

const MAIN_ID = 'contenu'

const NAV_ITEMS = [
  { to: '/mois', label: 'app.nav.months' },
  { to: '/etablissement', label: 'app.nav.establishment' },
] as const

/** Lien d'évitement : premier élément tabulable, envoie le focus sur le contenu. */
function SkipLink() {
  function handleClick(event: MouseEvent<HTMLAnchorElement>) {
    event.preventDefault()
    document.getElementById(MAIN_ID)?.focus()
  }
  return (
    <a
      href={`#${MAIN_ID}`}
      onClick={handleClick}
      className="sr-only rounded-md bg-background px-3 py-2 font-medium text-foreground shadow-md focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:ring-2 focus:ring-primary"
    >
      {t('app.shell.skipToContent')}
    </a>
  )
}

/**
 * Coquille de l'application (UX-DR1) : barre latérale fixe de 232 px (marque, deux entrées,
 * compte), contenu pleine largeur avec la marge `page-gutter`.
 */
export function AppLayout() {
  const session = useSession()

  return (
    <div className="min-h-screen bg-background">
      <SkipLink />
      <nav
        aria-label={t('app.shell.mainNav')}
        className="fixed inset-y-0 left-0 flex w-sidebar flex-col gap-6 overflow-y-auto border-r bg-background p-4"
      >
        {/* Marque provisoire : la story 2.1 affichera le nom et le logo de l'établissement. */}
        <Link
          to="/etablissement"
          className="rounded-sm typo-section-title text-foreground outline-none hover:underline focus-visible:ring-2 focus-visible:ring-primary"
        >
          {t('app.shell.brandUnconfigured')}
        </Link>
        <ul className="flex flex-col gap-1">
          {NAV_ITEMS.map((item) => (
            <li key={item.to}>
              <NavLink
                to={item.to}
                end
                className={({ isActive }) =>
                  cn(
                    'block rounded-md border-l-[3px] px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-primary',
                    isActive
                      ? 'border-primary bg-row-selected font-semibold text-foreground'
                      : 'border-transparent text-muted-foreground hover:bg-row-hover hover:text-foreground',
                  )
                }
              >
                {t(item.label)}
              </NavLink>
            </li>
          ))}
        </ul>
        <div className="mt-auto flex flex-col gap-2 border-t pt-4">
          {session.data && (
            <p className="typo-label break-words text-muted-foreground">
              {t('app.auth.signedInAs', { username: session.data.username })}
            </p>
          )}
          <LogoutButton />
        </div>
      </nav>
      <main id={MAIN_ID} tabIndex={-1} className="ml-sidebar min-w-0 p-page-gutter outline-none">
        <Outlet />
      </main>
    </div>
  )
}
