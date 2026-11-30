import {
  createContext,
  useCallback,
  useContext,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from 'react'

/**
 * Règle d'empilement des surcouches (UX-DR10), portée par le code partagé.
 *
 * - au plus un `Sheet` ouvert ;
 * - un `Dialog` ne s'ouvre jamais au-dessus d'un autre `Dialog` ni d'un `Sheet` ;
 * - seul un `AlertDialog` peut s'ouvrir au-dessus d'un `Sheet` (ou d'un `Dialog`).
 *
 * Une ouverture interdite est refusée : la surcouche reste fermée et l'erreur est
 * signalée par `console.error` en développement.
 */
export type OverlayKind = 'sheet' | 'dialog' | 'alert-dialog'

type Entry = { id: string; kind: OverlayKind }

/** Vrai si une surcouche `kind` peut s'ouvrir au-dessus de la pile `open` (de bas en haut). */
export function canOpen(kind: OverlayKind, open: readonly OverlayKind[]): boolean {
  if (kind === 'alert-dialog') return !open.includes('alert-dialog')
  // Sheet et Dialog : seulement au premier niveau.
  return open.length === 0
}

export type OverlayStore = {
  subscribe(listener: () => void): () => void
  snapshot(): readonly Entry[]
  /** Inscrit la surcouche si la règle le permet ; renvoie `false` sinon. */
  tryOpen(id: string, kind: OverlayKind): boolean
  close(id: string): void
}

export function createOverlayStore(): OverlayStore {
  let entries: readonly Entry[] = []
  const listeners = new Set<() => void>()
  const emit = () => listeners.forEach((listener) => listener())
  return {
    subscribe(listener) {
      listeners.add(listener)
      return () => listeners.delete(listener)
    },
    snapshot: () => entries,
    tryOpen(id, kind) {
      if (entries.some((entry) => entry.id === id)) return true
      if (!canOpen(kind, entries.map((entry) => entry.kind))) return false
      entries = [...entries, { id, kind }]
      emit()
      return true
    },
    close(id) {
      if (!entries.some((entry) => entry.id === id)) return
      entries = entries.filter((entry) => entry.id !== id)
      emit()
    },
  }
}

const OverlayStackContext = createContext<OverlayStore>(createOverlayStore())

/** Pile propre à un sous-arbre (tests) ; sans fournisseur, une pile unique pour l'application. */
export function OverlayStackProvider({ children }: { children: ReactNode }) {
  const [store] = useState(createOverlayStore)
  return <OverlayStackContext.Provider value={store}>{children}</OverlayStackContext.Provider>
}

function reportRefused(kind: OverlayKind, stack: readonly Entry[]) {
  if (import.meta.env.DEV) {
    console.error(
      `Ouverture refusée : « ${kind} » ne peut pas s'ouvrir au-dessus de [${stack
        .map((entry) => entry.kind)
        .join(', ')}] (règle d'empilement UX-DR10).`,
    )
  }
}

type OpenProps = {
  open?: boolean
  defaultOpen?: boolean
  onOpenChange?: (open: boolean) => void
}

/**
 * État d'ouverture d'une surcouche soumis à la règle d'empilement.
 * Fonctionne en mode contrôlé (`open`) comme non contrôlé (`defaultOpen`).
 */
export function useStackedOpen(kind: OverlayKind, { open, defaultOpen, onOpenChange }: OpenProps) {
  const store = useContext(OverlayStackContext)
  const id = useId()
  const stack = useSyncExternalStore(store.subscribe, store.snapshot, store.snapshot)
  const [internal, setInternal] = useState(defaultOpen ?? false)
  const desired = open ?? internal
  const registered = stack.some((entry) => entry.id === id)
  // Dernier rappel du parent, sans relancer l'inscription à chaque rendu.
  const onOpenChangeRef = useRef(onOpenChange)
  useLayoutEffect(() => {
    onOpenChangeRef.current = onOpenChange
  })

  // Ouverture demandée par le parent (mode contrôlé) ou initiale : inscrire ou refuser.
  useLayoutEffect(() => {
    if (!desired) {
      store.close(id)
      return
    }
    // Refusée : la surcouche reste fermée (non inscrite) et le parent en est informé.
    if (!store.tryOpen(id, kind)) {
      reportRefused(kind, store.snapshot())
      setInternal(false)
      onOpenChangeRef.current?.(false)
    }
  }, [desired, id, kind, store])

  useLayoutEffect(() => () => store.close(id), [id, store])

  // Vérifie seulement la règle : l'inscription n'a lieu que si l'ouverture est effective (effet ci-dessus).
  const handleOpenChange = useCallback(
    (next: boolean) => {
      const others = store.snapshot().filter((entry) => entry.id !== id)
      if (next && !canOpen(kind, others.map((entry) => entry.kind))) {
        reportRefused(kind, store.snapshot())
        return
      }
      setInternal(next)
      onOpenChange?.(next)
    },
    [id, kind, onOpenChange, store],
  )

  return { open: desired && registered, onOpenChange: handleOpenChange }
}
