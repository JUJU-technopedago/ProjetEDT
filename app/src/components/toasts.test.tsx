import { act, fireEvent, render, screen } from '@testing-library/react'
import { toast } from 'sonner'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { UNDO_DURATION_MS, toastUndo } from './toasts'
import { Toaster } from './ui/sonner'

describe('toastUndo', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
    render(<Toaster />)
  })

  afterEach(() => {
    act(() => {
      toast.dismiss()
      vi.runOnlyPendingTimers()
    })
    vi.useRealTimers()
  })

  function show(onUndo: () => void) {
    act(() => {
      toastUndo({ message: 'Professeur supprimé.', onUndo })
      vi.advanceTimersByTime(0)
    })
  }

  it('clic sur « Annuler » avant 10 s : onUndo appelé une fois, Toast fermé', () => {
    const onUndo = vi.fn()
    show(onUndo)
    expect(screen.getByText('Professeur supprimé.')).toBeTruthy()

    act(() => vi.advanceTimersByTime(UNDO_DURATION_MS - 1000))
    const undo = screen.getByRole('button', { name: 'Annuler' })
    fireEvent.click(undo)
    fireEvent.click(undo)
    act(() => vi.advanceTimersByTime(1000))

    expect(onUndo).toHaveBeenCalledTimes(1)
    expect(screen.queryByText('Professeur supprimé.')).toBeNull()
  })

  it('après 10 s : Toast disparu, onUndo jamais appelé', () => {
    const onUndo = vi.fn()
    show(onUndo)

    act(() => vi.advanceTimersByTime(UNDO_DURATION_MS - 100))
    expect(screen.getByText('Professeur supprimé.')).toBeTruthy()
    act(() => vi.advanceTimersByTime(1000))

    expect(screen.queryByText('Professeur supprimé.')).toBeNull()
    expect(onUndo).not.toHaveBeenCalled()
  })

  it('annonce par la zone aria-live de Sonner', () => {
    show(() => {})
    const region = screen.getByRole('region', { name: /Notifications/ })
    expect(region.getAttribute('aria-live')).toBe('polite')
    expect(region.textContent).toContain('Professeur supprimé.')
  })
})
