import { useEffect } from 'react'
import { useParams } from 'react-router'
import { AppLayout } from '@/features/shell/AppLayout'
import { NotFoundPage } from '@/features/shell/NotFoundPage'
import { StandalonePage } from '@/features/shell/StandalonePage'
import { EstablishmentsGate } from './EstablishmentsGate'
import { type Establishment, findEstablishment, rememberEstablishment } from './establishments'

/** Mémorise l'établissement où l'on entre, pour que `/` y ramène. */
function Remember({ id }: { id: number }) {
  useEffect(() => rememberEstablishment(id), [id])
  return null
}

function Scope({ establishments }: { establishments: Establishment[] }) {
  const { establishmentId } = useParams()
  const active = findEstablishment(establishments, establishmentId)
  // Inexistant ou non rattaché : même page introuvable, hors coquille.
  if (!active) {
    return (
      <StandalonePage>
        <NotFoundPage />
      </StandalonePage>
    )
  }
  return (
    <>
      <Remember id={active.id} />
      <AppLayout active={active} establishments={establishments} />
    </>
  )
}

/** `/e/:establishmentId/…` : coquille de l'établissement actif, porté par l'URL seule. */
export function EstablishmentScope() {
  return <EstablishmentsGate>{(establishments) => <Scope establishments={establishments} />}</EstablishmentsGate>
}
