import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { OverlayStackProvider, canOpen, createOverlayStore } from './overlay-stack'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogTitle,
  AlertDialogTrigger,
} from './ui/alert-dialog'
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from './ui/dialog'
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from './ui/sheet'

describe('canOpen (règle pure)', () => {
  it.each([
    ['sheet', [], true],
    ['dialog', [], true],
    ['alert-dialog', [], true],
    ['sheet', ['sheet'], false],
    ['alert-dialog', ['sheet'], true],
    ['dialog', ['dialog'], false],
    ['dialog', ['sheet'], false],
    ['sheet', ['dialog'], false],
    ['alert-dialog', ['dialog'], true],
    ['alert-dialog', ['sheet', 'alert-dialog'], false],
  ] as const)('%s au-dessus de %j : %s', (kind, open, expected) => {
    expect(canOpen(kind, open)).toBe(expected)
  })
})

describe('registre', () => {
  it('refuse une ouverture interdite et libère la place à la fermeture', () => {
    const store = createOverlayStore()
    expect(store.tryOpen('a', 'sheet')).toBe(true)
    expect(store.tryOpen('b', 'sheet')).toBe(false)
    expect(store.tryOpen('c', 'alert-dialog')).toBe(true)
    expect(store.snapshot().map((e) => e.id)).toEqual(['a', 'c'])
    store.close('c')
    store.close('a')
    expect(store.tryOpen('b', 'sheet')).toBe(true)
  })
})

function SheetWith({ children }: { children: React.ReactNode }) {
  return (
    <OverlayStackProvider>
      <Sheet>
        <SheetTrigger>Ouvrir A</SheetTrigger>
        <SheetContent>
          <SheetTitle>Panneau A</SheetTitle>
          <SheetDescription>Premier panneau</SheetDescription>
          {children}
        </SheetContent>
      </Sheet>
    </OverlayStackProvider>
  )
}

describe('empilement des surcouches', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('second Sheet : refusé, le premier reste seul, console.error en dev', async () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {})
    render(
      <SheetWith>
        <Sheet>
          <SheetTrigger>Ouvrir B</SheetTrigger>
          <SheetContent>
            <SheetTitle>Panneau B</SheetTitle>
            <SheetDescription>Second panneau</SheetDescription>
          </SheetContent>
        </Sheet>
      </SheetWith>,
    )
    const user = userEvent.setup()

    await user.click(screen.getByRole('button', { name: 'Ouvrir A' }))
    await user.click(await screen.findByRole('button', { name: 'Ouvrir B' }))

    expect(screen.getAllByRole('dialog')).toHaveLength(1)
    expect(screen.getByRole('dialog', { name: 'Panneau A' })).toBeTruthy()
    expect(screen.queryByText('Second panneau')).toBeNull()
    expect(error).toHaveBeenCalledWith(expect.stringContaining('Ouverture refusée'))
  })

  it('Dialog au-dessus d’un Sheet : refusé', async () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {})
    render(
      <SheetWith>
        <Dialog>
          <DialogTrigger>Ouvrir le dialogue</DialogTrigger>
          <DialogContent>
            <DialogTitle>Dialogue</DialogTitle>
            <DialogDescription>Contenu</DialogDescription>
          </DialogContent>
        </Dialog>
      </SheetWith>,
    )
    const user = userEvent.setup()

    await user.click(screen.getByRole('button', { name: 'Ouvrir A' }))
    await user.click(await screen.findByRole('button', { name: 'Ouvrir le dialogue' }))

    expect(screen.queryByRole('dialog', { name: 'Dialogue' })).toBeNull()
    expect(error).toHaveBeenCalledWith(expect.stringContaining('Ouverture refusée'))
  })

  it('alerte sur Sheet : ouverte au-dessus ; Échap la ferme et rend le focus au déclencheur', async () => {
    render(
      <SheetWith>
        <AlertDialog>
          <AlertDialogTrigger>Supprimer</AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogTitle>Supprimer ?</AlertDialogTitle>
            <AlertDialogDescription>Action définitive.</AlertDialogDescription>
            <AlertDialogCancel>Non</AlertDialogCancel>
            <AlertDialogAction>Oui</AlertDialogAction>
          </AlertDialogContent>
        </AlertDialog>
      </SheetWith>,
    )
    const user = userEvent.setup()

    await user.click(screen.getByRole('button', { name: 'Ouvrir A' }))
    const trigger = await screen.findByRole('button', { name: 'Supprimer' })
    await user.click(trigger)
    expect(await screen.findByRole('alertdialog', { name: 'Supprimer ?' })).toBeTruthy()

    await user.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('alertdialog')).toBeNull())
    expect(screen.getByRole('dialog', { name: 'Panneau A' })).toBeTruthy()
    await waitFor(() => expect(document.activeElement).toBe(trigger))
  })

  it('Échap sur le Sheet seul : fermé, focus rendu au déclencheur, place libérée', async () => {
    render(<SheetWith>{null}</SheetWith>)
    const user = userEvent.setup()
    const trigger = screen.getByRole('button', { name: 'Ouvrir A' })

    await user.click(trigger)
    await screen.findByRole('dialog', { name: 'Panneau A' })
    await user.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    await waitFor(() => expect(document.activeElement).toBe(trigger))
    await user.click(trigger)
    expect(await screen.findByRole('dialog', { name: 'Panneau A' })).toBeTruthy()
  })

  it('Sheet contrôlé dont le parent ignore onOpenChange(true) : la pile reste vide', async () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {})
    render(
      <OverlayStackProvider>
        <Sheet open={false} onOpenChange={() => {}}>
          <SheetTrigger>Ouvrir l'ignoré</SheetTrigger>
          <SheetContent>
            <SheetTitle>Panneau ignoré</SheetTitle>
            <SheetDescription>Jamais ouvert</SheetDescription>
          </SheetContent>
        </Sheet>
        <Sheet>
          <SheetTrigger>Ouvrir B</SheetTrigger>
          <SheetContent>
            <SheetTitle>Panneau B</SheetTitle>
            <SheetDescription>Second panneau</SheetDescription>
          </SheetContent>
        </Sheet>
      </OverlayStackProvider>,
    )
    const user = userEvent.setup()

    await user.click(screen.getByRole('button', { name: "Ouvrir l'ignoré" }))
    expect(screen.queryByRole('dialog')).toBeNull()
    await user.click(screen.getByRole('button', { name: 'Ouvrir B' }))

    expect(await screen.findByRole('dialog', { name: 'Panneau B' })).toBeTruthy()
    expect(error).not.toHaveBeenCalledWith(expect.stringContaining('Ouverture refusée'))
  })
})
