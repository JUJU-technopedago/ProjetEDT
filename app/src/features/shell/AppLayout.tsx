import { ChevronDownIcon } from 'lucide-react'
import { type MouseEvent, useRef } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { LogoutButton } from '@/features/auth/LogoutButton'
import { useSession } from '@/features/auth/session'
import {
  type Establishment,
  entryPath,
  establishmentPath,
  logoUrl,
  rememberEstablishment,
} from '@/features/establishments/establishments'
import { t } from '@/i18n'
import { cn } from '@/lib/utils'

const MAIN_ID = 'contenu'

const NAV_ITEMS = [
  { section: 'mois', label: 'app.nav.months' },
  { section: 'etablissement', label: 'app.nav.establishment' },
] as const

const BRAND_CLASS =
  'rounded-sm typo-section-title break-words text-foreground outline-none focus-visible:ring-2 focus-visible:ring-primary'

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

/** Logo de l'établissement, 32 px de haut au plus ; décoratif (le nom l'accompagne). */
function BrandLogo({ establishment, className }: { establishment: Establishment; className?: string }) {
  const src = logoUrl(establishment)
  if (!src) return null
  return <img src={src} alt="" className={cn('max-h-8 w-auto max-w-full shrink-0 object-contain', className)} />
}

/**
 * Marque : logo (s'il existe) et nom de l'établissement actif. Avec plusieurs établissements, bouton à chevron
 * ouvrant la liste (choix unique, l'actif sélectionné) ; un choix y entre (`entryPath` : ses mois,
 * ou Réglages tant qu'il n'est pas réglé) et le mémorise. Avec un seul, lien vers sa page
 * « Établissement ».
 */
function Brand({ active, establishments }: { active: Establishment; establishments: Establishment[] }) {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  // Choix menant à une autre page : le focus va à son <h1>, pas au déclencheur. Sinon
  // (page déjà affichée), Radix rend le focus au déclencheur.
  const chosen = useRef(false)

  if (establishments.length <= 1) {
    return (
      <Link
        to={establishmentPath(active.id, 'etablissement')}
        className={cn(BRAND_CLASS, 'flex flex-col items-start gap-2 hover:underline')}
      >
        <BrandLogo establishment={active} />
        <span className="min-w-0">{active.name}</span>
      </Link>
    )
  }
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          className={cn(
            BRAND_CLASS,
            'flex w-full items-center justify-between gap-2 text-left hover:bg-row-hover',
          )}
        >
          <span className="flex min-w-0 flex-col items-start gap-2">
            <BrandLogo establishment={active} />
            <span className="min-w-0">{active.name}</span>
          </span>
          <ChevronDownIcon aria-hidden="true" className="size-4 shrink-0" />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="start"
        className="w-(--radix-dropdown-menu-trigger-width) min-w-56"
        onCloseAutoFocus={(event) => {
          if (chosen.current) event.preventDefault()
          chosen.current = false
        }}
      >
        <DropdownMenuLabel>{t('app.shell.brandMenu')}</DropdownMenuLabel>
        <DropdownMenuRadioGroup
          value={String(active.id)}
          onValueChange={(value) => {
            const establishment = establishments.find((e) => String(e.id) === value)
            if (!establishment) return
            const target = entryPath(establishment)
            chosen.current = target.split('?')[0] !== pathname
            rememberEstablishment(establishment.id)
            navigate(target)
          }}
        >
          {establishments.map((establishment) => (
            <DropdownMenuRadioItem key={establishment.id} value={String(establishment.id)}>
              <BrandLogo establishment={establishment} className="max-h-5" />
              <span className="break-words">{establishment.name}</span>
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

/**
 * Coquille de l'application (UX-DR1) : barre latérale fixe de 232 px (marque, deux entrées,
 * compte), contenu pleine largeur avec la marge `page-gutter`. L'établissement actif vient
 * de l'URL (`/e/{id}/…`) ; il n'est gardé ni dans un état global ni côté serveur.
 */
export function AppLayout({
  active,
  establishments,
}: {
  active: Establishment
  establishments: Establishment[]
}) {
  const session = useSession()

  return (
    <div className="min-h-screen bg-background">
      <SkipLink />
      <nav
        aria-label={t('app.shell.mainNav')}
        className="fixed inset-y-0 left-0 flex w-sidebar flex-col gap-6 overflow-y-auto border-r bg-background p-4"
      >
        <Brand active={active} establishments={establishments} />
        <ul className="flex flex-col gap-1">
          {NAV_ITEMS.map((item) => (
            <li key={item.section}>
              <NavLink
                to={establishmentPath(active.id, item.section)}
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
