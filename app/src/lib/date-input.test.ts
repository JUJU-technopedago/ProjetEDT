import { describe, expect, it } from 'vitest'
import {
  completeSegment,
  daysInMonth,
  formatInputDate,
  invalidDateText,
  isoToSegments,
  parsePastedDate,
  segmentOrder,
  segmentsToIso,
  stepSegment,
  typeDigit,
} from './date-input'

describe('ordre des cases', () => {
  it('JJ/MM/AAAA et AAAA/MM/JJ', () => {
    expect(segmentOrder('DD/MM/YYYY')).toEqual(['day', 'month', 'year'])
    expect(segmentOrder('YYYY/MM/DD')).toEqual(['year', 'month', 'day'])
  })
})

describe('jours d’un mois', () => {
  it('mois de 30 et 31 jours, février bissextile ou non', () => {
    expect(daysInMonth(2027, 1)).toBe(31)
    expect(daysInMonth(2027, 4)).toBe(30)
    expect(daysInMonth(2027, 2)).toBe(28)
    expect(daysInMonth(2028, 2)).toBe(29)
    expect(daysInMonth(2100, 2)).toBe(28)
    expect(daysInMonth(2000, 2)).toBe(29)
  })
})

describe('ISO ↔ cases', () => {
  it('ISO → cases, et retour', () => {
    expect(isoToSegments('2027-03-10')).toEqual({ year: '2027', month: '03', day: '10' })
    expect(segmentsToIso({ year: '2027', month: '03', day: '10' })).toBe('2027-03-10')
  })

  it('valeur vide ou mal formée : cases vides', () => {
    expect(isoToSegments('')).toEqual({ year: '', month: '', day: '' })
    expect(isoToSegments('10/03/2027')).toEqual({ year: '', month: '', day: '' })
  })

  it('incomplet ou inexistant : chaîne vide', () => {
    expect(segmentsToIso({ year: '2027', month: '', day: '10' })).toBe('')
    expect(segmentsToIso({ year: '27', month: '03', day: '10' })).toBe('')
    expect(segmentsToIso({ year: '2027', month: '02', day: '31' })).toBe('')
    expect(segmentsToIso({ year: '2027', month: '02', day: '29' })).toBe('')
    expect(segmentsToIso({ year: '2028', month: '02', day: '29' })).toBe('2028-02-29')
    expect(segmentsToIso({ year: '2027', month: '13', day: '01' })).toBe('')
    expect(segmentsToIso({ year: '2027', month: '03', day: '00' })).toBe('')
    // Années à quatre chiffres seulement : 1000–9999.
    expect(segmentsToIso({ year: '0027', month: '03', day: '10' })).toBe('')
    expect(segmentsToIso({ year: '0999', month: '03', day: '10' })).toBe('')
    expect(segmentsToIso({ year: '1000', month: '03', day: '10' })).toBe('1000-03-10')
  })

  it('texte dans le format réglé', () => {
    expect(formatInputDate('2027-03-10', 'DD/MM/YYYY')).toBe('10/03/2027')
    expect(formatInputDate('2027-03-10', 'YYYY/MM/DD')).toBe('2027/03/10')
  })
})

describe('lecture d’un collage', () => {
  it('« 1/3/2027 », « 01-03-2027 », « 2027.03.01 » au format JJ/MM/AAAA', () => {
    const expected = { year: '2027', month: '03', day: '01' }
    expect(parsePastedDate('1/3/2027', 'DD/MM/YYYY')).toEqual(expected)
    expect(parsePastedDate('01-03-2027', 'DD/MM/YYYY')).toEqual(expected)
    expect(parsePastedDate('1-3-2027', 'DD/MM/YYYY')).toEqual(expected)
    expect(parsePastedDate('2027.03.01', 'DD/MM/YYYY')).toEqual(expected)
    expect(parsePastedDate(' 2027-03-01 ', 'DD/MM/YYYY')).toEqual(expected)
  })

  it('au format AAAA/MM/JJ', () => {
    expect(parsePastedDate('2027/03/01', 'YYYY/MM/DD')).toEqual({ year: '2027', month: '03', day: '01' })
    // L'année sur quatre chiffres en fin désigne l'ordre jour, mois, année.
    expect(parsePastedDate('1/3/2027', 'YYYY/MM/DD')).toEqual({ year: '2027', month: '03', day: '01' })
  })

  it('illisible : null', () => {
    expect(parsePastedDate('mardi', 'DD/MM/YYYY')).toBeNull()
    expect(parsePastedDate('10/03', 'DD/MM/YYYY')).toBeNull()
    expect(parsePastedDate('10/03/27', 'DD/MM/YYYY')).toBeNull()
    expect(parsePastedDate('32/03/2027', 'DD/MM/YYYY')).toBeNull()
    expect(parsePastedDate('10/13/2027', 'DD/MM/YYYY')).toBeNull()
    expect(parsePastedDate('1/2/3/2027', 'DD/MM/YYYY')).toBeNull()
    expect(parsePastedDate('', 'DD/MM/YYYY')).toBeNull()
  })
})

describe('frappe d’un chiffre', () => {
  it('jour : « 4 » ne peut pas recevoir de second chiffre → « 04 », case suivante', () => {
    expect(typeDigit('', '4', 'day', false)).toEqual({ value: '04', advance: true })
  })

  it('jour : « 1 » attend, « 10 » passe à la suivante', () => {
    expect(typeDigit('', '1', 'day', false)).toEqual({ value: '1', advance: false })
    expect(typeDigit('1', '0', 'day', true)).toEqual({ value: '10', advance: true })
    expect(typeDigit('3', '1', 'day', true)).toEqual({ value: '31', advance: true })
  })

  it('jour : un second chiffre qui dépasserait 31 recommence la case', () => {
    expect(typeDigit('3', '5', 'day', true)).toEqual({ value: '05', advance: true })
  })

  it('mois : « 2 » → « 02 » ; « 1 » attend', () => {
    expect(typeDigit('', '2', 'month', false)).toEqual({ value: '02', advance: true })
    expect(typeDigit('', '1', 'month', false)).toEqual({ value: '1', advance: false })
    expect(typeDigit('1', '2', 'month', true)).toEqual({ value: '12', advance: true })
    expect(typeDigit('0', '0', 'month', true)).toEqual({ value: '0', advance: false })
  })

  it('case déjà remplie, sans frappe en cours : le chiffre la remplace', () => {
    expect(typeDigit('10', '2', 'day', false)).toEqual({ value: '2', advance: false })
    expect(typeDigit('2027', '2', 'year', false)).toEqual({ value: '2', advance: false })
  })

  it('année : quatre chiffres', () => {
    expect(typeDigit('202', '7', 'year', true)).toEqual({ value: '2027', advance: true })
    expect(typeDigit('20', '2', 'year', true)).toEqual({ value: '202', advance: false })
  })

  it('case quittée avec un seul chiffre', () => {
    expect(completeSegment('4', 'day')).toBe('04')
    expect(completeSegment('1', 'month')).toBe('01')
    expect(completeSegment('0', 'day')).toBe('')
    expect(completeSegment('27', 'year')).toBe('27')
  })
})

describe('flèches', () => {
  const empty = { day: '', month: '', year: '' }

  it('jour « 31 », ↑ → « 01 » (boucle) ; « 01 », ↓ → « 31 »', () => {
    expect(stepSegment({ ...empty, day: '31' }, 'day', 1, 2026)).toBe('01')
    expect(stepSegment({ ...empty, day: '01' }, 'day', -1, 2026)).toBe('31')
  })

  it('le jour boucle sur la longueur du mois connu', () => {
    expect(stepSegment({ day: '28', month: '02', year: '2027' }, 'day', 1, 2026)).toBe('01')
    expect(stepSegment({ day: '28', month: '02', year: '2028' }, 'day', 1, 2026)).toBe('29')
    expect(stepSegment({ day: '01', month: '04', year: '' }, 'day', -1, 2026)).toBe('30')
  })

  it('mois : 12 → 01 ; case vide : minimum ou maximum', () => {
    expect(stepSegment({ ...empty, month: '12' }, 'month', 1, 2026)).toBe('01')
    expect(stepSegment(empty, 'month', 1, 2026)).toBe('01')
    expect(stepSegment(empty, 'month', -1, 2026)).toBe('12')
  })

  it('année : vide → année courante ; sinon ± 1', () => {
    expect(stepSegment(empty, 'year', 1, 2026)).toBe('2026')
    expect(stepSegment({ ...empty, year: '2027' }, 'year', 1, 2026)).toBe('2028')
    expect(stepSegment({ ...empty, year: '2027' }, 'year', -1, 2026)).toBe('2026')
  })

  it('année incomplète (« 202 ») : ↑ ou ↓ donne l’année courante ; jamais sous 1000', () => {
    expect(stepSegment({ ...empty, year: '202' }, 'year', 1, 2026)).toBe('2026')
    expect(stepSegment({ ...empty, year: '2' }, 'year', -1, 2026)).toBe('2026')
    expect(stepSegment({ ...empty, year: '1000' }, 'year', -1, 2026)).toBe('1000')
    expect(stepSegment({ ...empty, year: '0027' }, 'year', 1, 2026)).toBe('1000')
  })
})

describe('message', () => {
  it('date invalide : rappelle le format', () => {
    expect(invalidDateText('DD/MM/YYYY')).toBe('Date incomplète ou inexistante : saisir une date au format JJ/MM/AAAA.')
    expect(invalidDateText('YYYY/MM/DD')).toBe('Date incomplète ou inexistante : saisir une date au format AAAA/MM/JJ.')
  })
})
