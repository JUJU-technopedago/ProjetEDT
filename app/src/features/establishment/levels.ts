import { t } from '@/i18n'
import { cn } from '@/lib/utils'

/**
 * Niveaux CECRL d'un professeur (A1 à C2), chacun dans l'un de trois états : non autorisé,
 * autorisé, préféré (toujours autorisé). Dans la saisie d'une ligne, les niveaux tiennent en
 * un texte : « A1,A2,B1* » (`*` = préféré), dans l'ordre CECRL.
 */
export const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'] as const

export type Level = (typeof LEVELS)[number]
export type LevelState = 'off' | 'allowed' | 'preferred'

const PREFERRED_MARK = '*'

/** Texte de saisie → état de chaque niveau. */
export function parseLevels(value: string): Record<Level, LevelState> {
  const states = Object.fromEntries(LEVELS.map((level) => [level, 'off'])) as Record<Level, LevelState>
  for (const part of value.split(',')) {
    const preferred = part.endsWith(PREFERRED_MARK)
    const level = (preferred ? part.slice(0, -1) : part) as Level
    if (LEVELS.includes(level)) states[level] = preferred ? 'preferred' : 'allowed'
  }
  return states
}

/** État de chaque niveau → texte de saisie, dans l'ordre CECRL. */
export function formatLevels(states: Record<Level, LevelState>): string {
  return LEVELS.filter((level) => states[level] !== 'off')
    .map((level) => (states[level] === 'preferred' ? `${level}${PREFERRED_MARK}` : level))
    .join(',')
}

/** Niveaux autorisés et préférés (API) → texte de saisie. */
export function levelsText(allowed: readonly string[], preferred: readonly string[]): string {
  const states = parseLevels(allowed.join(','))
  for (const level of preferred) {
    if ((LEVELS as readonly string[]).includes(level)) states[level as Level] = 'preferred'
  }
  return formatLevels(states)
}

/** Texte de saisie → niveaux autorisés (préférés compris) et préférés, pour l'API. */
export function levelsOf(value: string): { allowed_levels: Level[]; preferred_levels: Level[] } {
  const states = parseLevels(value)
  return {
    allowed_levels: LEVELS.filter((level) => states[level] !== 'off'),
    preferred_levels: LEVELS.filter((level) => states[level] === 'preferred'),
  }
}

const NEXT: Record<LevelState, LevelState> = { off: 'allowed', allowed: 'preferred', preferred: 'off' }

/** Un clic (ou `Espace`) : non autorisé → autorisé → préféré → non autorisé. */
export function cycleLevel(value: string, level: Level): string {
  const states = parseLevels(value)
  states[level] = NEXT[states[level]]
  return formatLevels(states)
}

const LEVEL_STATE_KEYS: Record<LevelState, string> = {
  off: 'app.levels.off',
  allowed: 'app.levels.allowed',
  preferred: 'app.levels.preferred',
}

/** Nom accessible d'une pastille : « B1, préféré ». */
export const levelLabel = (level: string, state: LevelState) =>
  t('app.levels.pill', { level, state: t(LEVEL_STATE_KEYS[state]) })

/** Aspect d'une pastille (DESIGN.md `level-pill-*`) : pointillés, contour plein, fond plein + ★. */
export const levelPillClass = (state: LevelState) =>
  cn(
    'inline-flex h-7 min-w-10 items-center justify-center gap-0.5 rounded-full border px-2 text-xs font-medium tabular-nums',
    state === 'off' && 'border-dashed border-muted-foreground text-muted-foreground',
    state === 'allowed' && 'border-primary text-primary',
    state === 'preferred' && 'border-primary bg-primary text-primary-foreground',
  )
