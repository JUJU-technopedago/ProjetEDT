import { Navigate, useLocation } from 'react-router'
import { EstablishmentsGate } from './EstablishmentsGate'
import { type Section, entryPath, establishmentPath, resolveEstablishment } from './establishments'

/**
 * `/` et anciens liens (`/mois`, `/etablissement`) : mène à l'établissement résolu
 * (dernier mémorisé encore ouvert, sinon le seul), sinon au choix. Sans section (`/`),
 * l'entrée suit `entryPath` (Réglages tant que l'établissement n'est pas réglé) ; un
 * ancien lien garde sa section, sa recherche et son ancre.
 */
export function EstablishmentRedirect({ section }: { section?: Section }) {
  const { search, hash } = useLocation()
  return (
    <EstablishmentsGate>
      {(establishments) => {
        const target = resolveEstablishment(establishments)
        if (!target) return <Navigate to="/etablissements" replace />
        if (section === undefined) return <Navigate to={entryPath(target)} replace />
        return <Navigate to={`${establishmentPath(target.id, section)}${search}${hash}`} replace />
      }}
    </EstablishmentsGate>
  )
}
