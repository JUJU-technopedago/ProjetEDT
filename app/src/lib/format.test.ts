import { describe, expect, it } from 'vitest'
import {
  formatAbsence,
  formatCountry,
  formatDate,
  formatDayMonthYear,
  formatDuration,
  formatMonth,
  formatShortDate,
  formatTime,
  formatTimeRange,
  formatWeekday,
  todayIso,
} from './format'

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

describe('formatShortDate', () => {
  it('date ISO → « jeu. 8 avril »', () => {
    expect(formatShortDate('2027-04-08')).toBe('jeu. 8 avril')
    expect(() => formatShortDate('2027-04-31')).toThrow(RangeError)
  })
})

describe('formatDayMonthYear', () => {
  it('date ou horodatage ISO → « 29 novembre 2026 »', () => {
    expect(formatDayMonthYear('2026-11-29')).toBe('29 novembre 2026')
    expect(formatDayMonthYear('2026-11-29T23:30:00Z')).toBe('29 novembre 2026')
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

describe('formatDuration', () => {
  it('minutes → heures (« 60 h », « 55 h 30 », « 45 min »)', () => {
    expect(formatDuration(3600)).toBe('60 h')
    expect(formatDuration(3330)).toBe('55 h 30')
    expect(formatDuration(65)).toBe('1 h 05')
    expect(formatDuration(45)).toBe('45 min')
  })

  it.each([-1, 1.5])('refuse %j', (value) => {
    expect(() => formatDuration(value)).toThrow(RangeError)
  })
})

describe('formatTimeRange', () => {
  it('plage horaire : « 9 h–12 h », « 9 h–9 h 30 »', () => {
    expect(formatTimeRange(540, 720)).toBe('9 h–12 h')
    expect(formatTimeRange(540, 570)).toBe('9 h–9 h 30')
  })
})

describe('formatWeekday', () => {
  it('jour ISO → nom (« lundi ») ou initiale (« L »)', () => {
    expect([1, 2, 3, 4, 5, 6].map((day) => formatWeekday(day))).toEqual([
      'lundi',
      'mardi',
      'mercredi',
      'jeudi',
      'vendredi',
      'samedi',
    ])
    expect([1, 2, 3, 4, 5, 6].map((day) => formatWeekday(day, 'narrow')).join(' ')).toBe('L M M J V S')
  })

  it('style abrégé : « mar. »', () => {
    expect([1, 2, 3, 4, 5, 6].map((day) => formatWeekday(day, 'short')).join(' ')).toBe(
      'lun. mar. mer. jeu. ven. sam.',
    )
  })

  it.each([0, 8])('refuse %j', (value) => {
    expect(() => formatWeekday(value)).toThrow(RangeError)
  })
})

describe('formatAbsence', () => {
  const absence = (start_date: string, start_minute: number, end_date: string, end_minute: number) => ({
    start_date,
    start_minute,
    end_date,
    end_minute,
  })

  it('un jour : « mer. 10 mars · journée », « mer. 10 mars · 9 h–12 h »', () => {
    expect(formatAbsence(absence('2027-03-10', 0, '2027-03-10', 1440))).toBe('mer. 10 mars · journée')
    expect(formatAbsence(absence('2027-03-10', 540, '2027-03-10', 720))).toBe('mer. 10 mars · 9 h–12 h')
  })

  it('une période : « 3–14 mars », « 25 mars – 5 avril », « 3 mars 13 h – 14 mars »', () => {
    expect(formatAbsence(absence('2027-03-03', 0, '2027-03-14', 1440))).toBe('3–14 mars')
    expect(formatAbsence(absence('2027-03-25', 0, '2027-04-05', 1440))).toBe('25 mars – 5 avril')
    expect(formatAbsence(absence('2027-03-03', 780, '2027-03-14', 1440))).toBe('3 mars 13 h – 14 mars')
    expect(formatAbsence(absence('2027-03-03', 0, '2027-03-14', 780))).toBe('3 mars – 14 mars 13 h')
  })

  it('une période qui change d’année : années affichées', () => {
    expect(formatAbsence(absence('2027-12-28', 0, '2028-01-04', 1440))).toBe('28 décembre 2027 – 4 janvier 2028')
  })
})

describe('todayIso', () => {
  it('date locale du navigateur au format ISO', () => {
    expect(todayIso(new Date(2027, 2, 5, 23, 30))).toBe('2027-03-05')
  })
})
