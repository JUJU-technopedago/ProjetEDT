import { toast } from 'sonner'
import { t } from '@/i18n'

/** Durée du Toast « Annuler » (UX-DR33). */
export const UNDO_DURATION_MS = 10_000

/**
 * Toast de 10 s avec un bouton « Annuler ». `onUndo` est appelé au plus une fois, et
 * jamais si le Toast disparaît sans clic.
 */
export function toastUndo({ message, onUndo }: { message: string; onUndo: () => void }) {
  let undone = false
  return toast(message, {
    duration: UNDO_DURATION_MS,
    action: {
      label: t('app.toast.undo'),
      onClick: () => {
        if (undone) return
        undone = true
        onUndo()
      },
    },
  })
}

const SAVE_FAILED_ID = 'save-failed'

/** « Enregistrement impossible. Réessayer. » — un seul à la fois, la saisie n'est pas touchée. */
export function toastSaveFailed() {
  return toast.error(t('app.toast.saveFailed'), { id: SAVE_FAILED_ID })
}
