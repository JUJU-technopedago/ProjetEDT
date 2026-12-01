// Chemin de la dernière page titrée : `null` tant qu'aucune page n'a été affichée
// (premier chargement, y compris après une redirection ou un rechargement).
let lastPathname: string | null = null

/** Enregistre la page affichée ; vrai si l'on vient d'une autre page (navigation). */
export function enterPage(pathname: string): boolean {
  const previous = lastPathname
  lastPathname = pathname
  return previous !== null && previous !== pathname
}

/** Oublie la page précédente (tests : chaque rendu repart d'un premier chargement). */
export function resetPageTitleFocus(): void {
  lastPathname = null
}
