import { describe, expect, it } from 'vitest'
import fr from '../../i18n/fr.json'
import { t } from './i18n'

describe('t()', () => {
  it('clé imbriquée', () => {
    expect(t('app.auth.submit')).toBe('Se connecter')
    expect(t('app.pages.months.empty')).toBe('Aucun mois de planification.')
  })

  it('clé absente : renvoie la clé', () => {
    expect(t('app.inexistante.cle')).toBe('app.inexistante.cle')
    // Un nœud intermédiaire n'est pas un texte.
    expect(t('app.auth')).toBe('app.auth')
  })

  it('paramètres remplacés', () => {
    expect(t('app.auth.signedInAs', { username: 'julien' })).toBe('Connecté en tant que julien')
    expect(t('codes.TROP_DE_TENTATIVES', { wait_minutes: 15 })).toBe(
      'Trop de tentatives de connexion. Réessayer dans 15 min.',
    )
  })

  it('pluriel : forme choisie selon le nombre', () => {
    expect(t('codes.ONGLET_SALLES_FAIT', { count: 1 })).toBe('1 salle')
    expect(t('codes.ONGLET_SALLES_FAIT', { count: 4 })).toBe('4 salles')
    expect(t('codes.ONGLET_TYPES_COURS_FAIT', { count: 1 })).toBe('1 type de cours')
    expect(t('codes.ONGLET_TYPES_COURS_FAIT', { count: 2 })).toBe('2 types de cours')
    // Sans nombre, le texte reste tel quel.
    expect(t('codes.ONGLET_SALLES_FAIT')).toBe('{count, plural, one {# salle} other {# salles}}')
  })

  it('valeur de paramètre jamais réinterprétée', () => {
    expect(t('app.pages.establishment.rooms.deleted', { name: '{name}' })).toBe('Salle {name} supprimée.')
  })

  it('paramètre absent : conservé tel quel', () => {
    expect(t('app.auth.signedInAs')).toBe('Connecté en tant que {username}')
    expect(t('app.auth.signedInAs', { autre: 'x' })).toBe('Connecté en tant que {username}')
  })
})

/** Sources de la SPA, hors tests (qui citent volontairement des clés absentes). */
const sources = Object.entries(
  import.meta.glob<string>(['./**/*.{ts,tsx}', '!./**/*.test.{ts,tsx}', '!./api/schema.d.ts'], {
    query: '?raw',
    import: 'default',
    eager: true,
  }),
)

function lookup(key: string): unknown {
  let node: unknown = fr
  for (const part of key.split('.')) {
    node = typeof node === 'object' && node !== null ? (node as Record<string, unknown>)[part] : undefined
  }
  return node
}

describe('catalogue i18n/fr.json', () => {
  it('les sources sont bien lues', () => {
    expect(sources.length).toBeGreaterThan(10)
    expect(sources.some(([path]) => path.endsWith('AppLayout.tsx'))).toBe(true)
  })

  it('chaque clé app.* littérale utilisée existe dans fr.json', () => {
    const missing: string[] = []
    for (const [path, source] of sources) {
      for (const match of source.matchAll(/['"`](app\.[A-Za-z0-9_.]+)['"`]/g)) {
        if (typeof lookup(match[1]) !== 'string') missing.push(`${match[1]} (${path})`)
      }
    }
    expect(missing).toEqual([])
  })

  it('aucune clé app.* construite dynamiquement', () => {
    const dynamic: string[] = []
    for (const [path, source] of sources) {
      for (const match of source.matchAll(/`app\.[^`]*\$\{[^`]*`/g)) dynamic.push(`${match[0]} (${path})`)
    }
    expect(dynamic).toEqual([])
  })
})
