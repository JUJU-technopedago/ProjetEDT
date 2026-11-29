import { describe, expect, it } from 'vitest'
import { loginUrl, safeNext } from './next'

describe('safeNext', () => {
  it('garde un chemin interne', () => {
    expect(safeNext('/etablissement')).toBe('/etablissement')
    expect(safeNext('/mois/2026-11?onglet=profs#ligne')).toBe('/mois/2026-11?onglet=profs#ligne')
    expect(safeNext('/logins')).toBe('/logins')
    expect(safeNext('/etablissement?retour=/login')).toBe('/etablissement?retour=/login')
  })

  it.each([
    ['//evil.com'],
    ['/\\evil.com'],
    ['https://evil.com'],
    ['evil'],
    [''],
    ['/\t/evil.com'],
    ['/\n/evil.com'],
    ['/ /evil.com'],
    ['/a\\b'],
    ['/login'],
    ['/login?next=/etablissement'],
    ['/login#x'],
    ['/login/'],
    ['/login//'],
    ['/LOGIN'],
    ['/Login?x'],
    ['/LoGiN/#a'],
  ])('renvoie / pour %j', (next) => {
    expect(safeNext(next)).toBe('/')
  })

  it('renvoie / pour une valeur absente', () => {
    expect(safeNext(null)).toBe('/')
    expect(safeNext(undefined)).toBe('/')
  })
})

describe('loginUrl', () => {
  it('encode le chemin de retour', () => {
    expect(loginUrl('/etablissement?onglet=a')).toBe('/login?next=%2Fetablissement%3Fonglet%3Da')
    expect(loginUrl('/')).toBe('/login')
    expect(loginUrl('//evil.com')).toBe('/login')
  })
})
