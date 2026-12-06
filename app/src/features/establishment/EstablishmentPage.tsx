import { useParams, useSearchParams } from 'react-router'
import { TabsContent } from '@/components/ui/tabs'
import { findEstablishment, useEstablishments } from '@/features/establishments/establishments'
import { EmptyState } from '@/features/shell/EmptyState'
import { PageTitle } from '@/features/shell/PageTitle'
import { t } from '@/i18n'
import { CourseTypesPanel } from './CourseTypesPanel'
import { type TabName, codeText, useCountries, useSettings, useTabs } from './establishment-api'
import { LogoField } from './LogoField'
import { RoomsPanel } from './RoomsPanel'
import { SettingsForm } from './SettingsForm'
import { type StatusTab, StatusTabs } from './StatusTabs'
import { TeachersPanel } from './TeachersPanel'

const TABS: readonly TabName[] = ['reglages', 'types-de-cours', 'salles', 'professeurs', 'jours-feries']
const DEFAULT_TAB: TabName = 'reglages'

const TAB_LABELS: Record<TabName, string> = {
  reglages: 'app.pages.establishment.tabs.reglages',
  'types-de-cours': 'app.pages.establishment.tabs.types-de-cours',
  salles: 'app.pages.establishment.tabs.salles',
  professeurs: 'app.pages.establishment.tabs.professeurs',
  'jours-feries': 'app.pages.establishment.tabs.jours-feries',
}

/** État vide rédigé des onglets dont le contenu arrive avec la story 2.6. */
const EMPTY_TEXTS: Record<Exclude<TabName, 'reglages' | 'types-de-cours' | 'salles' | 'professeurs'>, string> = {
  'jours-feries': 'app.pages.establishment.empty.jours-feries',
}
const TAB_PARAM = 'onglet'

function isTab(value: string | null): value is TabName {
  return value !== null && (TABS as readonly string[]).includes(value)
}

function SettingsPanel({ establishmentId }: { establishmentId: number }) {
  const settings = useSettings(establishmentId)
  const countries = useCountries()
  const establishments = useEstablishments()
  const active = establishments.data && findEstablishment(establishments.data, String(establishmentId))

  if (settings.data && countries.data && active) {
    return (
      <div className="flex flex-col gap-6">
        {/* Remonté à chaque établissement : le brouillon repart de ses valeurs enregistrées. */}
        <SettingsForm
          key={establishmentId}
          establishmentId={establishmentId}
          settings={settings.data}
          countries={countries.data}
        />
        <LogoField establishment={active} />
      </div>
    )
  }
  // Liste des établissements en échec, ou établissement absent de la liste chargée.
  const noActive = establishments.isError || (establishments.data !== undefined && !active)
  if (settings.isError || countries.isError || noActive) {
    return <p role="alert">{t('app.pages.establishment.unavailable')}</p>
  }
  return (
    <p role="status" aria-live="polite">
      {t('app.pages.establishment.loading')}
    </p>
  )
}

/**
 * « Établissement » : cinq onglets (Réglages · Types de cours · Salles · Professeurs ·
 * Jours fériés). L'onglet ouvert vit dans l'URL (`?onglet=…`, défaut et valeur inconnue :
 * Réglages) ; état et résumé de chaque onglet sont calculés par le serveur.
 */
export function EstablishmentPage() {
  const establishmentId = Number(useParams().establishmentId)
  const [searchParams, setSearchParams] = useSearchParams()
  const requested = searchParams.get(TAB_PARAM)
  const current: TabName = isTab(requested) ? requested : DEFAULT_TAB
  const statuses = useTabs(establishmentId)

  const tabs: StatusTab[] = TABS.map((tab) => {
    const status = statuses.data?.find((s) => s.tab === tab)
    return {
      value: tab,
      label: t(TAB_LABELS[tab]),
      state: status?.state,
      summary: status ? codeText(status.summary.code, status.summary.params) : undefined,
    }
  })

  function handleTabChange(value: string) {
    setSearchParams(
      (params) => {
        const next = new URLSearchParams(params)
        next.set(TAB_PARAM, value)
        return next
      },
      { preventScrollReset: true },
    )
  }

  return (
    <>
      <PageTitle>{t('app.pages.establishment.title')}</PageTitle>
      <p className="mb-6 text-muted-foreground">{t('app.pages.establishment.lead')}</p>
      <StatusTabs
        tabs={tabs}
        value={current}
        onValueChange={handleTabChange}
        label={t('app.pages.establishment.tabsLabel')}
      >
        <TabsContent value="reglages">
          <SettingsPanel establishmentId={establishmentId} />
        </TabsContent>
        <TabsContent value="types-de-cours">
          {/* Remonté à chaque établissement : l'ordre et la saisie repartent du serveur. */}
          <CourseTypesPanel key={establishmentId} establishmentId={establishmentId} />
        </TabsContent>
        <TabsContent value="salles">
          {/* Remonté à chaque établissement : l'ordre et la saisie repartent du serveur. */}
          <RoomsPanel key={establishmentId} establishmentId={establishmentId} />
        </TabsContent>
        <TabsContent value="professeurs">
          {/* Remonté à chaque établissement : l'ordre et la saisie repartent du serveur. */}
          <TeachersPanel key={establishmentId} establishmentId={establishmentId} />
        </TabsContent>
        {Object.entries(EMPTY_TEXTS).map(([tab, text]) => (
          <TabsContent key={tab} value={tab}>
            <EmptyState>{t(text)}</EmptyState>
          </TabsContent>
        ))}
      </StatusTabs>
    </>
  )
}
