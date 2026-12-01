import { Link } from 'react-router'
import { LogoutButton } from '@/features/auth/LogoutButton'
import { PageTitle } from '@/features/shell/PageTitle'
import { StandalonePage } from '@/features/shell/StandalonePage'
import { t } from '@/i18n'
import { EstablishmentsGate } from './EstablishmentsGate'
import { establishmentPath, rememberEstablishment } from './establishments'

/**
 * « Choix de l'établissement » (`/etablissements`) : un clic sur un nom y entre. Sans
 * aucun établissement ouvert au compte, la même page le dit et propose de se déconnecter.
 */
export function ChooseEstablishmentPage() {
  return (
    <StandalonePage>
      <PageTitle>{t('app.pages.chooseEstablishment.title')}</PageTitle>
      <EstablishmentsGate>
        {(establishments) =>
          establishments.length === 0 ? (
            <p className="mb-4">{t('app.pages.chooseEstablishment.none')}</p>
          ) : (
            <ul className="mb-6 flex flex-col gap-1">
              {establishments.map((establishment) => (
                <li key={establishment.id}>
                  <Link
                    to={establishmentPath(establishment.id)}
                    onClick={() => rememberEstablishment(establishment.id)}
                    className="block rounded-md px-3 py-2 break-words outline-none hover:bg-row-hover focus-visible:ring-2 focus-visible:ring-primary"
                  >
                    {establishment.name}
                  </Link>
                </li>
              ))}
            </ul>
          )
        }
      </EstablishmentsGate>
      <LogoutButton />
    </StandalonePage>
  )
}
