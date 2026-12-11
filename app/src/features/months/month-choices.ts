/** Mois `AAAA-MM` décalé de `delta` mois. */
export function addMonths(month: string, delta: number): string {
  const [year, index] = month.split('-').map(Number)
  const total = year * 12 + (index - 1) + delta
  return `${String(Math.floor(total / 12)).padStart(4, '0')}-${String((total % 12) + 1).padStart(2, '0')}`
}

/** Premier et dernier jour (ISO) d'un mois `AAAA-MM`. */
export function monthBounds(month: string): { first: string; last: string } {
  const [year, index] = month.split('-').map(Number)
  const days = new Date(Date.UTC(year, index, 0)).getUTCDate()
  return { first: `${month}-01`, last: `${month}-${String(days).padStart(2, '0')}` }
}

/**
 * Mois proposés à la création (décision 3A) : du mois précédant le mois courant jusqu'au
 * mois courant + 12. `today` : date ISO du jour.
 */
export function monthChoices(today: string): string[] {
  const current = today.slice(0, 7)
  return Array.from({ length: 14 }, (_, index) => addMonths(current, index - 1))
}

/** Mois sélectionné par défaut : le premier non créé à partir du mois prochain. */
export function defaultMonth(today: string, created: ReadonlySet<string>): string | undefined {
  const next = addMonths(today.slice(0, 7), 1)
  return monthChoices(today).find((month) => month >= next && !created.has(month))
}
