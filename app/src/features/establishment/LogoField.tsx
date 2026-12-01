import { useId, useRef, type ChangeEvent } from 'react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { type Establishment, logoUrl } from '@/features/establishments/establishments'
import { t } from '@/i18n'
import { codeText, refusal, useRemoveLogo, useUploadLogo } from './establishment-api'

/**
 * Logo de l'établissement : aperçu, « Remplacer » (ou « Ajouter un logo ») et « Retirer ».
 * Le fichier choisi est envoyé aussitôt (PNG ou SVG, 1 Mo au plus, vérifiés par le
 * serveur) ; un refus s'affiche sous le champ et le logo précédent reste en place.
 */
export function LogoField({ establishment }: { establishment: Establishment }) {
  const inputRef = useRef<HTMLInputElement>(null)
  const labelId = useId()
  const hintId = useId()
  const errorId = useId()
  const upload = useUploadLogo(establishment.id)
  const remove = useRemoveLogo(establishment.id)
  const src = logoUrl(establishment)
  const pending = upload.isPending || remove.isPending
  const error = refusal(upload.error)

  function handleChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    // Le même fichier pourra être choisi de nouveau.
    event.target.value = ''
    if (!file) return
    remove.reset()
    upload.mutate(file, { onSuccess: () => toast.success(t('app.pages.establishment.logo.saved')) })
  }

  function handleRemove() {
    upload.reset()
    remove.mutate(undefined, { onSuccess: () => toast.success(t('app.pages.establishment.logo.removed')) })
  }

  return (
    <div role="group" aria-labelledby={labelId} className="flex flex-col gap-1">
      <span id={labelId} className="typo-label font-medium">
        {t('app.pages.establishment.logo.label')}
      </span>
      <div className="flex flex-wrap items-center gap-3">
        {src ? (
          <img
            src={src}
            alt={t('app.pages.establishment.logo.preview')}
            className="max-h-16 w-auto max-w-48 rounded-sm border object-contain p-1"
          />
        ) : (
          <span className="text-muted-foreground">{t('app.pages.establishment.logo.none')}</span>
        )}
        <input
          ref={inputRef}
          type="file"
          accept="image/png,image/svg+xml,.png,.svg"
          className="sr-only"
          tabIndex={-1}
          aria-hidden="true"
          data-testid="logo-input"
          onChange={handleChange}
        />
        <Button
          disabled={pending}
          aria-describedby={error ? `${hintId} ${errorId}` : hintId}
          onClick={() => inputRef.current?.click()}
        >
          {src ? t('app.pages.establishment.logo.replace') : t('app.pages.establishment.logo.add')}
        </Button>
        {src && (
          <Button disabled={pending} onClick={handleRemove}>
            {t('app.pages.establishment.logo.remove')}
          </Button>
        )}
      </div>
      <p id={hintId} className="typo-label text-muted-foreground">
        {t('app.pages.establishment.logo.hint')}
      </p>
      <p id={errorId} role="alert" className="typo-label text-destructive empty:hidden">
        {error ? codeText(error.code, error.params) : ''}
      </p>
    </div>
  )
}
