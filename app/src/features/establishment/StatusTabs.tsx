import { CircleCheckIcon, CircleIcon, CircleXIcon, TriangleAlertIcon, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { t } from '@/i18n'
import { cn } from '@/lib/utils'

export type TabState = 'todo' | 'done' | 'warning' | 'blocking'

export type StatusTab = {
  value: string
  label: string
  /** État calculé par le serveur ; absent tant qu'il n'est pas connu. */
  state?: TabState
  summary?: string
}

const STATES: Record<TabState, { icon: LucideIcon; className: string; text: string }> = {
  todo: { icon: CircleIcon, className: 'text-muted-foreground', text: 'app.statusTabs.states.todo' },
  done: { icon: CircleCheckIcon, className: 'text-status-ok', text: 'app.statusTabs.states.done' },
  warning: { icon: TriangleAlertIcon, className: 'text-status-warning', text: 'app.statusTabs.states.warning' },
  blocking: { icon: CircleXIcon, className: 'text-status-violation', text: 'app.statusTabs.states.blocking' },
}

/** « Libellé, état, résumé » ; le résumé est omis s'il répète l'état (« À faire »). */
function accessibleName(label: string, state: string | undefined, summary: string | undefined): string {
  const repeats = state !== undefined && summary !== undefined && summary.toLocaleLowerCase('fr') === state.toLocaleLowerCase('fr')
  return [label, state, repeats ? undefined : summary].filter(Boolean).join(', ')
}

/**
 * Barre d'onglets avec état (UX-DR8, `tab-status-*`) : devant chaque libellé, une icône
 * d'état (cercle vide, coche, triangle, croix) dans la couleur du jeton ; le résumé
 * s'affiche dessous en `typo-label`. L'état est aussi donné en texte accessible.
 * Le contenu (`TabsContent`) est passé en enfant.
 */
export function StatusTabs({
  tabs,
  value,
  onValueChange,
  label,
  children,
}: {
  tabs: readonly StatusTab[]
  value: string
  onValueChange: (value: string) => void
  label: string
  children: ReactNode
}) {
  return (
    <Tabs value={value} onValueChange={onValueChange} className="gap-4">
      <TabsList aria-label={label} className="flex-wrap">
        {tabs.map((tab) => {
          const state = tab.state ? STATES[tab.state] : undefined
          const Icon = state?.icon
          return (
            <TabsTrigger
              key={tab.value}
              value={tab.value}
              // Nom accessible : libellé, état en texte, résumé (« Réglages, terminé, … »).
              aria-label={accessibleName(tab.label, state && t(state.text), tab.summary)}
              className="flex-col items-start gap-0 text-left"
            >
              <span className="flex items-center gap-1.5">
                {Icon && <Icon aria-hidden="true" className={cn('size-4', state.className)} />}
                <span>{tab.label}</span>
              </span>
              {tab.summary && <span className="typo-label font-normal text-muted-foreground">{tab.summary}</span>}
            </TabsTrigger>
          )
        })}
      </TabsList>
      {children}
    </Tabs>
  )
}
