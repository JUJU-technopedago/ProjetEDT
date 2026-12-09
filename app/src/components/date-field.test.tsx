import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import type { DateInputFormat } from '@/lib/date-input'
import { DateField } from './date-field'

beforeAll(() => {
  // jsdom n'implémente pas ResizeObserver (Popover).
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver
})

/** Champ dans un formulaire minimal : la valeur ISO émise est relevée par `onChange`. */
function renderField({
  format = 'DD/MM/YYYY' as DateInputFormat,
  initial = '',
  min,
  max,
}: { format?: DateInputFormat; initial?: string; min?: string; max?: string } = {}) {
  const onChange = vi.fn()
  const onSubmit = vi.fn()
  function Harness() {
    const [value, setValue] = useState(initial)
    return (
      <form
        aria-label="Formulaire"
        onSubmit={(event) => {
          event.preventDefault()
          onSubmit(value)
        }}
      >
        <span id="label">Jour</span>
        <DateField
          id="champ"
          format={format}
          value={value}
          min={min}
          max={max}
          onChange={(next) => {
            onChange(next)
            setValue(next)
          }}
          aria-labelledby="label"
        />
        <button type="button">Après</button>
      </form>
    )
  }
  render(<Harness />)
  const group = screen.getByRole('group', { name: 'Jour' })
  const segments = within(group).getAllByRole('spinbutton')
  const shown = (segment: HTMLElement) => (segment as HTMLInputElement).value || (segment as HTMLInputElement).placeholder
  const text = () => segments.map(shown).join(' / ')
  const last = () => onChange.mock.calls.at(-1)?.[0]
  return { group, segments, text, last, onChange, onSubmit, shown }
}

describe('champ de date à segments', () => {
  it('trois cases nommées, rangées selon le format, vides « JJ / MM / AAAA »', () => {
    const dmy = renderField()
    expect(dmy.segments.map((segment) => segment.getAttribute('aria-label'))).toEqual(['jour', 'mois', 'année'])
    expect(dmy.text()).toBe('JJ / MM / AAAA')
    expect(screen.getByText('JJ/MM/AAAA')).toBeTruthy()
    expect(dmy.group.getAttribute('aria-describedby')).toContain('champ-hint')
  })

  it('format AAAA/MM/JJ : année, mois, jour ; aide « AAAA/MM/JJ »', () => {
    const ymd = renderField({ format: 'YYYY/MM/DD', initial: '2027-03-10' })
    expect(ymd.segments.map((segment) => segment.getAttribute('aria-label'))).toEqual(['année', 'mois', 'jour'])
    expect(ymd.text()).toBe('2027 / 03 / 10')
    expect(screen.getByText('AAAA/MM/JJ')).toBeTruthy()
  })

  it('chaque case annonce son nom et sa valeur (« jour, 10 »)', () => {
    const { segments } = renderField({ initial: '2027-03-10' })
    expect(segments[0].getAttribute('aria-label')).toBe('jour')
    expect(segments[0].getAttribute('aria-valuetext')).toBe('10')
    expect(segments[0].getAttribute('aria-valuenow')).toBe('10')
    expect(segments[1].getAttribute('aria-valuetext')).toBe('3')
    expect(segments[0].getAttribute('aria-valuemax')).toBe('31')
  })

  it('saisie JJ/MM : « 10/03/2027 » → `2027-03-10`', async () => {
    const user = userEvent.setup()
    const field = renderField()
    await user.click(field.segments[0])
    await user.keyboard('10/03/2027')
    expect(field.text()).toBe('10 / 03 / 2027')
    expect(field.last()).toBe('2027-03-10')
  })

  it('saisie AAAA/MM : « 2027/03/10 » → `2027-03-10`', async () => {
    const user = userEvent.setup()
    const field = renderField({ format: 'YYYY/MM/DD' })
    await user.click(field.segments[0])
    await user.keyboard('20270310')
    expect(field.text()).toBe('2027 / 03 / 10')
    expect(field.last()).toBe('2027-03-10')
  })

  it('saut de case : « 4 » → jour « 04 », curseur sur le mois', async () => {
    const user = userEvent.setup()
    const field = renderField()
    await user.click(field.segments[0])
    await user.keyboard('4')
    expect(field.shown(field.segments[0])).toBe('04')
    expect(document.activeElement).toBe(field.segments[1])
  })

  it('« 1/3/2027 » : le séparateur complète la case et passe à la suivante', async () => {
    const user = userEvent.setup()
    const field = renderField()
    await user.click(field.segments[0])
    await user.keyboard('1/3/2027')
    expect(field.text()).toBe('01 / 03 / 2027')
    expect(field.last()).toBe('2027-03-01')
  })

  it('flèches : jour « 31 », ↑ → « 01 » ; ↓ revient à « 31 »', async () => {
    const user = userEvent.setup()
    const field = renderField({ initial: '2027-03-31' })
    await user.click(field.segments[0])
    await user.keyboard('{ArrowUp}')
    expect(field.shown(field.segments[0])).toBe('01')
    expect(field.last()).toBe('2027-03-01')
    await user.keyboard('{ArrowDown}')
    expect(field.shown(field.segments[0])).toBe('31')
  })

  it('← / → changent de case, Tab sort du champ', async () => {
    const user = userEvent.setup()
    const field = renderField({ initial: '2027-03-10' })
    await user.click(field.segments[0])
    await user.keyboard('{ArrowRight}')
    expect(document.activeElement).toBe(field.segments[1])
    await user.keyboard('{ArrowRight}')
    expect(document.activeElement).toBe(field.segments[2])
    await user.keyboard('{ArrowLeft}')
    expect(document.activeElement).toBe(field.segments[1])
    // Une seule case dans l'ordre de tabulation : Tab va au bouton calendrier, puis au-delà.
    await user.tab()
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Choisir dans le calendrier Jour' }))
    await user.tab()
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Après' }))
  })

  it('Retour arrière vide la case ; la valeur devient incomplète', async () => {
    const user = userEvent.setup()
    const field = renderField({ initial: '2027-03-10' })
    await user.click(field.segments[1])
    await user.keyboard('{Backspace}')
    expect(field.text()).toBe('10 / MM / 2027')
    expect(field.last()).toBe('')
  })

  it('collage « 1-3-2027 » (JJ/MM/AAAA) : cases « 01 / 03 / 2027 », valeur `2027-03-01`', async () => {
    const user = userEvent.setup()
    const field = renderField()
    await user.click(field.segments[0])
    await user.paste('1-3-2027')
    expect(field.text()).toBe('01 / 03 / 2027')
    expect(field.last()).toBe('2027-03-01')
  })

  it('collage « 2027.03.01 » au format AAAA/MM/JJ', async () => {
    const user = userEvent.setup()
    const field = renderField({ format: 'YYYY/MM/DD' })
    await user.click(field.segments[1])
    await user.paste('2027.03.01')
    expect(field.text()).toBe('2027 / 03 / 01')
    expect(field.last()).toBe('2027-03-01')
  })

  it('collage illisible (« mardi ») : cases inchangées', async () => {
    const user = userEvent.setup()
    const field = renderField({ initial: '2027-03-10' })
    await user.click(field.segments[0])
    await user.paste('mardi')
    expect(field.text()).toBe('10 / 03 / 2027')
    expect(field.onChange).not.toHaveBeenCalled()
  })

  it('date inexistante (31/02/2027) : erreur sous le champ, valeur vide', async () => {
    const user = userEvent.setup()
    const field = renderField()
    await user.click(field.segments[0])
    await user.keyboard('31022027')
    const error = screen.getByRole('alert')
    expect(error.textContent).toBe('Date incomplète ou inexistante : saisir une date au format JJ/MM/AAAA.')
    expect(field.group.getAttribute('aria-invalid')).toBe('true')
    expect(field.group.getAttribute('aria-describedby')?.split(' ')).toContain(error.id)
    // Jamais de date émise.
    expect(field.onChange.mock.calls.every(([value]) => value === '')).toBe(true)
  })

  it('incomplet (« 10 / MM / 2027 ») : signalé quand on quitte le champ', async () => {
    const user = userEvent.setup()
    const field = renderField()
    await user.click(field.segments[0])
    await user.keyboard('10{ArrowRight}2027')
    expect(screen.queryByRole('alert')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Après' }))
    expect(screen.getByRole('alert').textContent).toBe(
      'Date incomplète ou inexistante : saisir une date au format JJ/MM/AAAA.',
    )
    expect(field.onChange.mock.calls.every(([value]) => value === '')).toBe(true)
  })

  it('hors des bornes `min` / `max` : erreur, valeur vide', async () => {
    const user = userEvent.setup()
    const field = renderField({ min: '2027-01-01', max: '2027-12-31', initial: '2027-07-14' })
    await user.click(field.segments[2])
    await user.keyboard('2028')
    expect(screen.getByRole('alert').textContent).toBe('Choisir une date entre le 01/01/2027 et le 31/12/2027.')
    expect(field.last()).toBe('')
  })

  it('erreur affichée : chaque case porte aussi `aria-invalid`', async () => {
    const user = userEvent.setup()
    const field = renderField()
    for (const segment of field.segments) expect(segment.getAttribute('aria-invalid')).toBeNull()
    await user.click(field.segments[0])
    await user.keyboard('31022027')
    for (const segment of field.segments) expect(segment.getAttribute('aria-invalid')).toBe('true')
  })

  it('clavier virtuel : des chiffres arrivant par `input` (sans keydown) remplissent les cases et avancent', () => {
    const field = renderField()
    field.segments[0].focus()
    // Un clavier virtuel n'envoie que l'événement `input` : la case reçoit son nouveau texte.
    fireEvent.change(field.segments[0], { target: { value: '1' } })
    expect(field.shown(field.segments[0])).toBe('1')
    fireEvent.change(field.segments[0], { target: { value: '10' } })
    expect(field.shown(field.segments[0])).toBe('10')
    expect(document.activeElement).toBe(field.segments[1])
    fireEvent.change(field.segments[1], { target: { value: '3' } })
    expect(field.shown(field.segments[1])).toBe('03')
    expect(document.activeElement).toBe(field.segments[2])
    for (const year of ['2', '20', '202', '2027']) fireEvent.change(field.segments[2], { target: { value: year } })
    expect(field.text()).toBe('10 / 03 / 2027')
    expect(field.last()).toBe('2027-03-10')
    // Effacement au clavier virtuel : la case se vide.
    fireEvent.change(field.segments[1], { target: { value: '0' } })
    expect(field.shown(field.segments[1])).toBe('MM')
  })

  it('Entrée dans une case envoie le formulaire, la case complétée d’abord', async () => {
    const user = userEvent.setup()
    const field = renderField({ initial: '2027-03-10' })
    await user.click(field.segments[1])
    await user.keyboard('4{Enter}')
    expect(field.onSubmit).toHaveBeenCalledWith('2027-04-10')
  })

  it('année à moins de 1000 (« 0027 ») : refusée, jamais émise', async () => {
    const user = userEvent.setup()
    const field = renderField()
    await user.click(field.segments[0])
    await user.keyboard('10030027')
    expect(field.text()).toBe('10 / 03 / 0027')
    expect(screen.getByRole('alert').textContent).toBe(
      'Date incomplète ou inexistante : saisir une date au format JJ/MM/AAAA.',
    )
    expect(field.onChange.mock.calls.every(([value]) => value === '')).toBe(true)
  })

  it('↑ sur une année incomplète (« 202 ») : l’année courante', async () => {
    const user = userEvent.setup()
    const field = renderField()
    await user.click(field.segments[0])
    await user.keyboard('1003202{ArrowUp}')
    const year = String(new Date().getFullYear())
    expect(field.shown(field.segments[2])).toBe(year)
    expect(field.last()).toBe(`${year}-03-10`)
  })

  it('valeur posée de l’extérieur : les cases suivent', () => {
    function Outer() {
      const [value, setValue] = useState('2027-03-10')
      return (
        <>
          <span id="l">Au</span>
          <DateField id="au" format="DD/MM/YYYY" value={value} onChange={setValue} aria-labelledby="l" />
          <button type="button" onClick={() => setValue('2027-12-24')}>
            Poser
          </button>
        </>
      )
    }
    render(<Outer />)
    screen.getByRole('button', { name: 'Poser' }).click()
    return waitFor(() =>
      expect(
        within(screen.getByRole('group', { name: 'Au' }))
          .getAllByRole('spinbutton')
          .map((segment) => (segment as HTMLInputElement).value),
      ).toEqual(['24', '12', '2027']),
    )
  })
})

describe('bouton calendrier', () => {
  it('ouvre le mois de la date saisie ; un clic sur le 10 mars 2027 remplit les cases et referme', async () => {
    const user = userEvent.setup()
    const field = renderField({ initial: '2027-03-05' })
    await user.click(screen.getByRole('button', { name: 'Choisir dans le calendrier Jour' }))

    const grid = await screen.findByRole('grid', { name: 'mars 2027' })
    await user.click(within(grid).getByRole('button', { name: /mercredi 10 mars 2027/ }))

    expect(field.text()).toBe('10 / 03 / 2027')
    expect(field.last()).toBe('2027-03-10')
    await waitFor(() => expect(screen.queryByRole('grid')).toBeNull())
  })

  it('format AAAA/MM/JJ : cases remplies dans le format réglé', async () => {
    const user = userEvent.setup()
    const field = renderField({ format: 'YYYY/MM/DD', initial: '2027-03-05' })
    await user.click(screen.getByRole('button', { name: 'Choisir dans le calendrier Jour' }))
    const grid = await screen.findByRole('grid', { name: 'mars 2027' })
    await user.click(within(grid).getByRole('button', { name: /10 mars 2027/ }))
    expect(field.text()).toBe('2027 / 03 / 10')
    expect(field.last()).toBe('2027-03-10')
  })

  it('sans date saisie : le mois courant, semaine commençant le lundi', async () => {
    const user = userEvent.setup()
    renderField()
    await user.click(screen.getByRole('button', { name: 'Choisir dans le calendrier Jour' }))
    const month = new Intl.DateTimeFormat('fr-FR', { month: 'long', year: 'numeric' }).format(new Date())
    const grid = await screen.findByRole('grid', { name: month })
    // En-têtes des jours (masqués aux lecteurs d'écran : chaque jour porte son nom complet).
    const weekdays = Array.from(grid.querySelectorAll('th'), (header) => header.getAttribute('aria-label'))
    expect(weekdays[0]).toBe('lundi')
    expect(weekdays[6]).toBe('dimanche')
  })

  it('le nom du bouton reprend le libellé du champ', () => {
    renderField()
    expect(screen.getByRole('button', { name: 'Choisir dans le calendrier Jour' })).toBeTruthy()
  })

  it('bornes `min` / `max` : les jours hors bornes sont désactivés', async () => {
    const user = userEvent.setup()
    renderField({ min: '2027-03-05', max: '2027-03-20', initial: '2027-03-10' })
    await user.click(screen.getByRole('button', { name: 'Choisir dans le calendrier Jour' }))
    const grid = await screen.findByRole('grid', { name: 'mars 2027' })
    const day = (name: RegExp) => within(grid).getByRole('button', { name }) as HTMLButtonElement
    expect(day(/ 4 mars 2027/).disabled).toBe(true)
    expect(day(/ 5 mars 2027/).disabled).toBe(false)
    expect(day(/20 mars 2027/).disabled).toBe(false)
    expect(day(/21 mars 2027/).disabled).toBe(true)
  })

  it('au clavier : → puis Entrée choisit le lendemain de la date saisie', async () => {
    const user = userEvent.setup()
    const field = renderField({ initial: '2027-03-10' })
    await user.click(screen.getByRole('button', { name: 'Choisir dans le calendrier Jour' }))
    await screen.findByRole('grid', { name: 'mars 2027' })
    await waitFor(() => expect(document.activeElement?.getAttribute('aria-label')).toMatch(/10 mars 2027/))
    await user.keyboard('{ArrowRight}{Enter}')
    expect(field.last()).toBe('2027-03-11')
  })
})
