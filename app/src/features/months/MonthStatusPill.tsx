import { PencilLineIcon, type LucideIcon } from 'lucide-react'
import { t } from '@/i18n'
import { cn } from '@/lib/utils'
import type { MonthStatus } from './months-api'

const STATUSES: Record<MonthStatus, { icon: LucideIcon; className: string; label: string }> = {
  // `month-status-preparing` : neutre (DESIGN.md).
  preparing: {
    icon: PencilLineIcon,
    className: 'bg-muted text-muted-foreground',
    label: 'app.pages.months.status.preparing',
  },
}

/** Statut d'un mois, calculé par le serveur : pilule avec icône et libellé (jamais la couleur seule). */
export function MonthStatusPill({ status, className }: { status: MonthStatus; className?: string }) {
  const { icon: Icon, className: tone, label } = STATUSES[status]
  return (
    <span
      data-status={status}
      className={cn('inline-flex w-fit shrink-0 items-center gap-1 rounded-full px-2 py-0.5 typo-label', tone, className)}
    >
      <Icon aria-hidden="true" className="size-3" />
      {t(label)}
    </span>
  )
}
