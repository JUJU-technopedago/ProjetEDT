import fr from '../../i18n/fr.json'

type Catalogue = { [key: string]: string | Catalogue }

const catalogue: Catalogue = fr

/** Renvoie le texte de la clé `a.b.c` du catalogue, en remplaçant les paramètres `{nom}`. */
export function t(key: string, params: Record<string, string | number> = {}): string {
  let node: string | Catalogue | undefined = catalogue
  for (const part of key.split('.')) {
    node = typeof node === 'object' ? node[part] : undefined
  }
  if (typeof node !== 'string') return key
  return node.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in params ? String(params[name]) : match,
  )
}
