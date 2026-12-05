import { describe, expect, it } from 'vitest'
import { codeText } from './establishment-api'

describe('codeText', () => {
  it('paramètres « …_minutes » rendus en durée', () => {
    expect(codeText('VOLUME_COURS_INVALIDE', { field: 'planned_minutes', min_minutes: 1, max_minutes: 60000 })).toBe(
      'Le volume par groupe doit être compris entre 1 min et 1 000 h.',
    )
    expect(codeText('VOLUME_INCOHERENT', { planned_minutes: 3600, possible_minutes: 3330 })).toBe(
      '60 h prévues, horaires : 55 h 30',
    )
  })

  it('autres paramètres numériques inchangés', () => {
    expect(codeText('ONGLET_TYPES_COURS_FAIT', { count: 2 })).toBe('2 types de cours')
  })
})
