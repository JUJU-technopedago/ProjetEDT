import { useState } from 'react'
import { toast } from 'sonner'
import { ApiRequestError, isApiError } from '@/api/client'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { toastUndo } from '@/components/toasts'
import { t } from '@/i18n'
import { EditableTable, EditableTableSkeleton, type EditableColumn } from './EditableTable'
import { codeText } from './establishment-api'
import { type Room, type RoomState, useRoomMutations, useRooms } from './rooms-api'

type RoomDraft = { name: string }

const COLUMNS: readonly EditableColumn<RoomDraft>[] = [
  { key: 'name', header: t('app.pages.establishment.rooms.name'), kind: 'text', className: 'w-full' },
]
const EMPTY: RoomDraft = { name: '' }

/** Refus d'une écriture hors de la grille (suppression, « Annuler ») : Toast du code. */
function toastRefusal(error: unknown) {
  if (error instanceof ApiRequestError && error.status < 500 && isApiError(error.body)) {
    toast.error(codeText(error.body.code, error.body.params))
  }
}

/**
 * Onglet Salles : tableau éditable des salles de l'établissement actif. Chaque création,
 * renommage ou suppression réussi offre « Annuler » (10 s), qui demande au serveur de
 * rétablir l'état précédent.
 */
export function RoomsPanel({ establishmentId }: { establishmentId: number }) {
  const rooms = useRooms(establishmentId)
  const { create, rename, remove, restore } = useRoomMutations(establishmentId)
  // La salle reste connue pendant la fermeture animée du dialogue (titre inchangé).
  const [toDelete, setToDelete] = useState<Room | null>(null)
  const [confirming, setConfirming] = useState(false)

  function offerUndo(message: string, roomId: number, expected: RoomState | null, previous: RoomState | null) {
    toastUndo({
      message,
      onUndo: () => restore.mutate({ roomId, expected, previous }, { onError: toastRefusal }),
    })
  }

  async function handleCreate(draft: RoomDraft) {
    const room = await create.mutateAsync(draft.name)
    offerUndo(t('app.pages.establishment.rooms.created', { name: room.name }), room.id, { name: room.name }, null)
    return room
  }

  async function handleUpdate(previous: Room, draft: RoomDraft) {
    const room = await rename.mutateAsync({ roomId: previous.id, name: draft.name })
    if (room.name !== previous.name) {
      offerUndo(
        t('app.pages.establishment.rooms.renamed', { previous: previous.name, name: room.name }),
        room.id,
        { name: room.name },
        { name: previous.name },
      )
    }
    return room
  }

  function askDelete(room: Room) {
    setToDelete(room)
    setConfirming(true)
  }

  function confirmDelete() {
    const room = toDelete
    setConfirming(false)
    if (!room) return
    remove.mutate(room.id, {
      onSuccess: () =>
        offerUndo(t('app.pages.establishment.rooms.deleted', { name: room.name }), room.id, null, { name: room.name }),
      onError: toastRefusal,
    })
  }

  // Une relecture en échec garde le tableau affiché (données en cache).
  if (rooms.isError && !rooms.data) return <p role="alert">{t('app.pages.establishment.rooms.unavailable')}</p>
  if (!rooms.data) {
    return <EditableTableSkeleton columns={COLUMNS.length + 2} label={t('app.pages.establishment.rooms.loading')} />
  }

  return (
    <>
      <EditableTable
        rows={rooms.data}
        columns={COLUMNS}
        toDraft={(room) => ({ name: room.name })}
        emptyDraft={EMPTY}
        onCreate={handleCreate}
        onUpdate={handleUpdate}
        onDelete={askDelete}
        rowLabel={(room) => room.name}
        deleteLabel={(room) => t('app.pages.establishment.rooms.delete', { name: room.name })}
        caption={t('app.pages.establishment.rooms.caption')}
        addLabel={t('app.pages.establishment.rooms.add')}
        emptyText={t('app.pages.establishment.rooms.emptyText')}
        emptyAddLabel={t('app.pages.establishment.rooms.emptyAdd')}
      />
      <AlertDialog open={confirming} onOpenChange={setConfirming}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {t('app.pages.establishment.rooms.confirmTitle', { name: toDelete?.name ?? '' })}
            </AlertDialogTitle>
            <AlertDialogDescription>{t('app.pages.establishment.rooms.confirmBody')}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{t('app.pages.establishment.rooms.confirmCancel')}</AlertDialogCancel>
            <AlertDialogAction variant="destructive" onClick={confirmDelete}>
              {t('app.pages.establishment.rooms.confirmAction')}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}
