import { useId, useMemo, useState, type FormEvent, type ReactNode } from 'react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Combobox } from '@/components/ui/combobox'
import { t } from '@/i18n'
import { formatCountry } from '@/lib/format'
import { type Country, type Settings, codeText, refusal, useSaveSettings } from './establishment-api'

type Draft = {
  name: string
  country: string | null
  zone: string | null
  threshold: string
}

type Field = keyof Draft

/** Champ visé par chaque refus du serveur. */
const FIELD_OF_CODE: Record<string, Field> = {
  NOM_ETABLISSEMENT_INVALIDE: 'name',
  PAYS_NON_SUPPORTE: 'country',
  ZONE_INVALIDE: 'zone',
  SEUIL_HORS_BORNES: 'threshold',
}

const FRANCE = 'FR'

/** Option « Aucune région » de la liste des régions (envoyée `null`). */
const NO_REGION = '__aucune-region__'

/** Zones de jours fériés de la France (`calendrier.api.gouv.fr`) ; code inconnu affiché tel quel. */
const ZONE_LABELS: Record<string, string> = {
  metropole: 'app.pages.establishment.zones.metropole',
  'alsace-moselle': 'app.pages.establishment.zones.alsace-moselle',
  guadeloupe: 'app.pages.establishment.zones.guadeloupe',
  guyane: 'app.pages.establishment.zones.guyane',
  'la-reunion': 'app.pages.establishment.zones.la-reunion',
  martinique: 'app.pages.establishment.zones.martinique',
  mayotte: 'app.pages.establishment.zones.mayotte',
  'nouvelle-caledonie': 'app.pages.establishment.zones.nouvelle-caledonie',
  'polynesie-francaise': 'app.pages.establishment.zones.polynesie-francaise',
  'saint-barthelemy': 'app.pages.establishment.zones.saint-barthelemy',
  'saint-martin': 'app.pages.establishment.zones.saint-martin',
  'saint-pierre-et-miquelon': 'app.pages.establishment.zones.saint-pierre-et-miquelon',
  'wallis-et-futuna': 'app.pages.establishment.zones.wallis-et-futuna',
}

function draftOf(settings: Settings): Draft {
  return {
    name: settings.name,
    country: settings.country_code,
    zone: settings.holiday_zone,
    threshold: String(settings.overtime_threshold_pct),
  }
}

/** Seuil saisi tel quel (champ numérique) ; vide = `null`. Le serveur vérifie la règle. */
function thresholdValue(text: string): number | null {
  if (text.trim() === '') return null
  const value = Number(text)
  return Number.isNaN(value) ? null : value
}

const INPUT_CLASS =
  'h-9 w-full rounded-md border bg-background px-3 outline-none focus-visible:ring-[3px] focus-visible:ring-ring aria-invalid:border-destructive'

function FormField({
  id,
  label,
  error,
  hint,
  children,
}: {
  id: string
  label: string
  error?: string
  hint?: string
  children: (describedBy: string | undefined) => ReactNode
}) {
  const ids = [hint ? `${id}-hint` : null, error ? `${id}-error` : null].filter(Boolean)
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} id={`${id}-label`} className="typo-label font-medium">
        {label}
      </label>
      {children(ids.length > 0 ? ids.join(' ') : undefined)}
      {hint && (
        <p id={`${id}-hint`} className="typo-label text-muted-foreground">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} role="alert" className="typo-label text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}

/**
 * Onglet Réglages : nom, pays, zone (France) ou région (pays qui en a), seuil ; « Enregistrer », seul bouton
 * principal, actif dès qu'une valeur change. Un refus s'écrit sous son champ, la saisie
 * reste en place ; un succès rafraîchit la marque, la liste et les onglets.
 */
export function SettingsForm({
  establishmentId,
  settings,
  countries,
}: {
  establishmentId: number
  settings: Settings
  countries: readonly Country[]
}) {
  const id = useId()
  const [saved, setSaved] = useState(() => draftOf(settings))
  const [draft, setDraft] = useState(saved)
  // Dernières valeurs reçues du serveur : un rafraîchissement (autre compte, autre onglet)
  // remplace le formulaire tant que rien n'y a été modifié.
  const [source, setSource] = useState(settings)
  const save = useSaveSettings(establishmentId)

  const countryOptions = useMemo(
    () =>
      countries
        .map((country) => ({ value: country.code, label: formatCountry(country.code) }))
        .sort((a, b) => a.label.localeCompare(b.label, 'fr')),
    [countries],
  )
  const zones = countries.find((country) => country.code === FRANCE)?.holiday_zones ?? []
  const zoneOptions = zones.map((zone) => ({ value: zone, label: ZONE_LABELS[zone] ? t(ZONE_LABELS[zone]) : zone }))

  const isFrance = draft.country === FRANCE
  // Régions du pays choisi (python-holidays) : vide pour la France et un pays sans région.
  const regions = useMemo(
    () => (isFrance ? [] : (countries.find((country) => country.code === draft.country)?.regions ?? [])),
    [countries, draft.country, isFrance],
  )
  const hasRegions = regions.length > 0
  const regionOptions = useMemo(
    () => [
      { value: NO_REGION, label: t('app.pages.establishment.settings.regionNone') },
      ...regions
        .map((region) => ({ value: region.code, label: region.name }))
        .sort((a, b) => a.label.localeCompare(b.label, 'fr')),
    ],
    [regions],
  )
  // Zone (France) ou région : seul champ porté par `holiday_zone`.
  const hasZoneField = isFrance || hasRegions
  const changed =
    draft.name !== saved.name ||
    draft.country !== saved.country ||
    (hasZoneField && draft.zone !== saved.zone) ||
    draft.threshold !== saved.threshold
  if (settings !== source) {
    setSource(settings)
    if (!changed) {
      const next = draftOf(settings)
      setSaved(next)
      setDraft(next)
    }
  }
  // Pas d'enregistrement sans pays : un établissement non réglé le choisit d'abord.
  const canSave = changed && draft.country !== null
  const failure = refusal(save.error)
  const errorField = failure ? FIELD_OF_CODE[failure.code] : undefined
  const errorText = failure ? codeText(failure.code, failure.params) : undefined
  const errorFor = (field: Field) => (errorField === field ? errorText : undefined)

  function update(patch: Partial<Draft>) {
    setDraft((current) => ({ ...current, ...patch }))
    // Le refus portait sur l'ancienne saisie : il disparaît dès qu'on la corrige.
    if (save.error) save.reset()
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!canSave || save.isPending) return
    save.mutate(
      {
        name: draft.name,
        country_code: draft.country,
        holiday_zone: hasZoneField ? draft.zone : null,
        overtime_threshold_pct: thresholdValue(draft.threshold),
      },
      {
        onSuccess: (data) => {
          const next = draftOf(data)
          setSaved(next)
          setDraft(next)
          toast.success(t('app.pages.establishment.settings.saved'))
        },
      },
    )
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="flex max-w-xl flex-col gap-4">
      <FormField id={`${id}-name`} label={t('app.pages.establishment.settings.name')} error={errorFor('name')}>
        {(describedBy) => (
          <input
            id={`${id}-name`}
            value={draft.name}
            onChange={(e) => update({ name: e.target.value })}
            aria-invalid={errorFor('name') ? true : undefined}
            aria-describedby={describedBy}
            className={INPUT_CLASS}
          />
        )}
      </FormField>
      <FormField id={`${id}-country`} label={t('app.pages.establishment.settings.country')} error={errorFor('country')}>
        {(describedBy) => (
          <Combobox
            id={`${id}-country`}
            options={countryOptions}
            value={draft.country}
            onValueChange={(value) => {
              // Changer de pays remet la zone ou la région à vide (sauf retour au pays enregistré).
              if (value !== draft.country) update({ country: value, zone: value === saved.country ? saved.zone : null })
            }}
            placeholder={t('app.pages.establishment.settings.countryPlaceholder')}
            searchPlaceholder={t('app.pages.establishment.settings.countrySearch')}
            aria-labelledby={`${id}-country-label`}
            aria-describedby={describedBy}
            aria-invalid={errorFor('country') ? true : undefined}
          />
        )}
      </FormField>
      {isFrance && (
        <FormField id={`${id}-zone`} label={t('app.pages.establishment.settings.zone')} error={errorFor('zone')}>
          {(describedBy) => (
            <Combobox
              id={`${id}-zone`}
              options={zoneOptions}
              value={draft.zone}
              onValueChange={(value) => update({ zone: value })}
              placeholder={t('app.pages.establishment.settings.zonePlaceholder')}
              aria-labelledby={`${id}-zone-label`}
              aria-describedby={describedBy}
              aria-invalid={errorFor('zone') ? true : undefined}
            />
          )}
        </FormField>
      )}
      {hasRegions && (
        <FormField id={`${id}-region`} label={t('app.pages.establishment.settings.region')} error={errorFor('zone')}>
          {(describedBy) => (
            <Combobox
              id={`${id}-region`}
              options={regionOptions}
              value={draft.zone ?? NO_REGION}
              onValueChange={(value) => update({ zone: value === NO_REGION ? null : value })}
              searchPlaceholder={t('app.pages.establishment.settings.regionSearch')}
              aria-labelledby={`${id}-region-label`}
              aria-describedby={describedBy}
              aria-invalid={errorFor('zone') ? true : undefined}
            />
          )}
        </FormField>
      )}
      <FormField
        id={`${id}-threshold`}
        label={t('app.pages.establishment.settings.threshold')}
        hint={t('app.pages.establishment.settings.thresholdHint')}
        error={errorFor('threshold')}
      >
        {(describedBy) => (
          <span className="flex items-center gap-2">
            <input
              id={`${id}-threshold`}
              type="number"
              inputMode="numeric"
              step={1}
              value={draft.threshold}
              onChange={(e) => update({ threshold: e.target.value })}
              aria-invalid={errorFor('threshold') ? true : undefined}
              aria-describedby={describedBy}
              className={`${INPUT_CLASS} w-24 typo-numeric`}
            />
            <span aria-hidden="true">%</span>
          </span>
        )}
      </FormField>
      {failure && !errorField && (
        <p role="alert" className="typo-label text-destructive">
          {errorText}
        </p>
      )}
      <div>
        <Button type="submit" variant="primary" disabled={!canSave || save.isPending}>
          {save.isPending ? t('app.pages.establishment.settings.saving') : t('app.pages.establishment.settings.save')}
        </Button>
      </div>
    </form>
  )
}
