import { within } from '@testing-library/react'
import type userEvent from '@testing-library/user-event'

type User = ReturnType<typeof userEvent.setup>

/**
 * Champ de date à segments (`components/date-field.tsx`) nommé `name` dans `scope` : le
 * groupe le plus profond de ce nom (un formulaire peut l'entourer d'un groupe homonyme).
 */
export function dateGroup(scope: HTMLElement, name: string): HTMLElement {
  const groups = within(scope).getAllByRole('group', { name })
  return groups.at(-1)!
}

/** Cases du champ, dans l'ordre affiché. */
export function dateSegments(scope: HTMLElement, name: string): HTMLElement[] {
  return within(dateGroup(scope, name)).getAllByRole('spinbutton')
}

/** Texte affiché par le champ : « 10/03/2027 », « JJ/MM/AAAA » quand il est vide. */
export function dateText(scope: HTMLElement, name: string): string {
  return dateSegments(scope, name)
    .map((segment) => {
      const input = segment as HTMLInputElement
      return input.value || input.placeholder
    })
    .join('/')
}

/** Clique la première case puis tape `text` au clavier (« 10/03/2027 », ou des chiffres seuls). */
export async function typeDate(user: User, scope: HTMLElement, name: string, text: string) {
  await user.click(dateSegments(scope, name)[0])
  await user.keyboard(text)
}
