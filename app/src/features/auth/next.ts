/**
 * Chemin de retour après connexion : seulement un chemin interne.
 *
 * Accepté : commence par `/`, sans `//` ni `/\` en tête (URL relative au protocole),
 * sans caractère de contrôle ni espace (que le navigateur pourrait retirer). Sinon `/`.
 */
export function safeNext(next: string | null | undefined): string {
  if (typeof next !== 'string' || !next.startsWith('/')) return '/'
  if (next.startsWith('//') || next.startsWith('/\\')) return '/'
  // eslint-disable-next-line no-control-regex
  if (/[\u0000- \u007f\\]/.test(next)) return '/'
  // Pas de retour vers l'écran de connexion lui-même (casse et « / » finaux ignorés).
  const pathname = next.split(/[?#]/, 1)[0].replace(/\/+$/, '').toLowerCase()
  if (pathname === '/login') return '/'
  return next
}

/** URL de l'écran de connexion qui ramène à `path` ensuite. */
export function loginUrl(path: string): string {
  const next = safeNext(path)
  return next === '/' ? '/login' : `/login?next=${encodeURIComponent(next)}`
}
