import fr from '../../i18n/fr.json'

type Catalogue = { [key: string]: string | Catalogue }

const catalogue: Catalogue = fr

const pluralRules = new Intl.PluralRules('fr-FR')

/** `{n, plural, one {# salle} other {# salles}}` : forme choisie par `Intl.PluralRules`, `#` = n. */
const PLURAL = /\{(\w+), plural,((?:\s*\w+ \{[^{}]*\})+)\s*\}/g
const PLURAL_FORM = /(\w+) \{([^{}]*)\}/g

function plural(name: string, forms: string, params: Record<string, string | number>, match: string): string {
  const value = params[name]
  if (typeof value !== 'number') return match
  const choices = Object.fromEntries(Array.from(forms.matchAll(PLURAL_FORM), (form) => [form[1], form[2]]))
  const chosen = choices[pluralRules.select(value)] ?? choices.other
  return chosen === undefined ? match : chosen.replaceAll('#', String(value))
}

/**
 * Renvoie le texte de la clé `a.b.c` du catalogue, en remplaçant les paramètres `{nom}`
 * et les pluriels `{nom, plural, one {…} other {…}}`.
 */
export function t(key: string, params: Record<string, string | number> = {}): string {
  let node: string | Catalogue | undefined = catalogue
  for (const part of key.split('.')) {
    node = typeof node === 'object' ? node[part] : undefined
  }
  if (typeof node !== 'string') return key
  return node
    .replace(PLURAL, (match, name: string, forms: string) => plural(name, forms, params, match))
    .replace(/\{(\w+)\}/g, (match, name: string) => (name in params ? String(params[name]) : match))
}
