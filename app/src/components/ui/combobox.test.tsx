import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { Combobox } from './combobox'

beforeAll(() => {
  // jsdom n'implémente ni ResizeObserver (Popover) ni scrollIntoView (cmdk).
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver
  Element.prototype.scrollIntoView ??= () => {}
})

describe('Combobox', () => {
  it('homonymes : choisir le second renvoie sa propre valeur', async () => {
    const onValueChange = vi.fn()
    render(
      <Combobox
        aria-label="Professeur"
        options={[
          { value: 'p1', label: 'Claire Martin' },
          { value: 'p2', label: 'Claire Martin' },
        ]}
        value={null}
        onValueChange={onValueChange}
      />,
    )
    const user = userEvent.setup()

    await user.click(screen.getByRole('combobox', { name: 'Professeur' }))
    const options = await screen.findAllByRole('option', { name: 'Claire Martin' })
    expect(options).toHaveLength(2)
    await user.click(options[1])

    expect(onValueChange).toHaveBeenCalledTimes(1)
    expect(onValueChange).toHaveBeenCalledWith('p2')
  })
})
