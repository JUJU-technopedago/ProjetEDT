import { describe, expect, it } from 'vitest'
import { formatCountry, formatDate, formatMonth, formatTime } from './format'

describe('formatDate', () => {
  it('date ISO → jour de la semaine, jour, mois', () => {
    expect(formatDate('2027-03-02')).toBe('mardi 2 mars')
    expect(formatDate('2026-11-30')).toBe('lundi 30 novembre')
    expect(formatDate('2027-03-02', { year: true })).toBe('mardi 2 mars 2027')
  })

  it("ne dépend pas du fuseau du navigateur (premier et dernier jour de l'année)", () => {
    expect(formatDate('2027-01-01')).toBe('vendredi 1 janvier')
    expect(formatDate('2026-12-31')).toBe('jeudi 31 décembre')
  })

  it.each(['2027-02-30', '2027-13-01', '02/03/2027', ''])('refuse %j', (value) => {
    expect(() => formatDate(value)).toThrow(RangeError)
  })
})

describe('formatMonth', () => {
  it('mois ISO → « mars 2027 »', () => {
    expect(formatMonth('2027-03')).toBe('mars 2027')
    expect(formatMonth('2027-03-15')).toBe('mars 2027')
    expect(formatMonth('2026-12')).toBe('décembre 2026')
  })

  it.each(['2027-00', '2027', 'mars', '2027-02-30'])('refuse %j', (value) => {
    expect(() => formatMonth(value)).toThrow(RangeError)
  })
})

describe('formatTime', () => {
  it('minutes entières → heure sur 24 h', () => {
    expect(formatTime(540)).toBe('9 h')
    expect(formatTime(570)).toBe('9 h 30')
    expect(formatTime(545)).toBe('9 h 05')
    expect(formatTime(0)).toBe('0 h')
    expect(formatTime(18 * 60 + 15)).toBe('18 h 15')
    expect(formatTime(1440)).toBe('24 h')
  })

  it.each([-1, 1441, 9.5, Number.NaN])('refuse %j', (value) => {
    expect(() => formatTime(value)).toThrow(RangeError)
  })
})

describe('formatCountry', () => {
  it('code ISO → nom du pays en français', () => {
    expect(formatCountry('FR')).toBe('France')
    expect(formatCountry('DE')).toBe('Allemagne')
  })

  it('code invalide : rendu tel quel', () => {
    expect(formatCountry('?')).toBe('?')
  })
})
