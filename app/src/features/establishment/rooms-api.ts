import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiRequestError, api } from '@/api/client'
import type { components } from '@/api/schema'
import { establishmentsQueryKey } from '@/features/establishments/establishments'
import { tabsQueryKey, toastIfSaveFailed } from './establishment-api'

export type Room = components['schemas']['RoomResponse']
export type RoomState = components['schemas']['RoomState']

export const roomsQueryKey = (id: number) => [...establishmentsQueryKey, id, 'rooms'] as const

const path = (id: number) => ({ params: { path: { establishment_id: id } } })
const roomPath = (id: number, roomId: number) => ({ params: { path: { establishment_id: id, room_id: roomId } } })

/** Salles de l'établissement, en ordre alphabétique naturel (tri du serveur). */
export function useRooms(id: number) {
  return useQuery({
    queryKey: roomsQueryKey(id),
    queryFn: async () => {
      const { data, error, response } = await api.GET('/api/establishments/{establishment_id}/rooms', path(id))
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
  })
}

/**
 * Écritures sur les salles. Chacune part tout de suite ; un refus (4xx) est affiché par
 * l'appelant, un échec réseau ou 5xx garde le Toast commun. Après chaque écriture, la liste
 * des salles et l'état des onglets sont relus.
 */
export function useRoomMutations(id: number) {
  const queryClient = useQueryClient()
  const key = roomsQueryKey(id)
  const options = {
    meta: { ownErrorMessage: true },
    onError: toastIfSaveFailed,
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: key }),
        queryClient.invalidateQueries({ queryKey: tabsQueryKey(id) }),
      ]),
  }
  // La réponse est posée dans le cache tout de suite : pas d'ancien nom affiché en attendant
  // la relecture.
  const setRooms = (update: (rooms: Room[]) => Room[]) =>
    queryClient.setQueryData<Room[]>(key, (rooms) => (rooms ? update(rooms) : rooms))

  const create = useMutation({
    ...options,
    mutationFn: async (name: string) => {
      const { data, error, response } = await api.POST('/api/establishments/{establishment_id}/rooms', {
        ...path(id),
        body: { name },
      })
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    onSuccess: (room: Room) => setRooms((rooms) => [...rooms, room]),
  })

  const rename = useMutation({
    ...options,
    mutationFn: async ({ roomId, name }: { roomId: number; name: string }) => {
      const { data, error, response } = await api.PUT('/api/establishments/{establishment_id}/rooms/{room_id}', {
        ...roomPath(id, roomId),
        body: { name },
      })
      if (data) return data
      throw new ApiRequestError(response.status, error)
    },
    onSuccess: (room: Room) => setRooms((rooms) => rooms.map((r) => (r.id === room.id ? room : r))),
  })

  const remove = useMutation({
    ...options,
    mutationFn: async (roomId: number) => {
      const { error, response } = await api.DELETE(
        '/api/establishments/{establishment_id}/rooms/{room_id}',
        roomPath(id, roomId),
      )
      if (response.ok) return roomId
      throw new ApiRequestError(response.status, error)
    },
    onSuccess: (roomId: number) => setRooms((rooms) => rooms.filter((r) => r.id !== roomId)),
  })

  /** « Annuler » : rétablit `previous` si la salle est toujours dans l'état `expected`. */
  const restore = useMutation({
    ...options,
    mutationFn: async ({
      roomId,
      expected,
      previous,
    }: {
      roomId: number
      expected: RoomState | null
      previous: RoomState | null
    }) => {
      const { error, response } = await api.POST('/api/establishments/{establishment_id}/rooms/{room_id}/restore', {
        ...roomPath(id, roomId),
        body: { expected, previous },
      })
      if (response.ok) return
      throw new ApiRequestError(response.status, error)
    },
  })

  return { create, rename, remove, restore }
}
