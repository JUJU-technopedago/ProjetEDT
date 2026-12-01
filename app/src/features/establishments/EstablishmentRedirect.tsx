import { Navigate, useLocation } from 'react-router'
import { EstablishmentsGate } from './EstablishmentsGate'
import { type Section, establishmentPath, resolveEstablishment } from './establishments'

/**
 * `/` et anciens liens (`/mois`, `/etablissement`) : mène à la même section de
 * l'établissement résolu (dernier mémorisé encore ouvert, sinon le seul), sinon au choix.
 */
export function EstablishmentRedirect({ section = 'mois' }: { section?: Section }) {
  const { search, hash } = useLocation()
  return (
    <EstablishmentsGate>
      {(establishments) => {
        const target = resolveEstablishment(establishments)
        if (!target) return <Navigate to="/etablissements" replace />
        return <Navigate to={`${establishmentPath(target.id, section)}${search}${hash}`} replace />
      }}
    </EstablishmentsGate>
  )
}
