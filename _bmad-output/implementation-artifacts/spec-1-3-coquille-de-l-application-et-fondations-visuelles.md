---
title: 'Story 1.3 : Coquille de l''application et fondations visuelles'
type: 'feature'
created: '2026-11-30'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'e76c600cb9645c6ce91917f88091e2fd1300f03b'
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-emploi-du-temps-2026-11-29/DESIGN.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Après connexion, la SPA n'affiche qu'une page provisoire (état du serveur + « Se déconnecter ») : pas de coquille, pas de jetons visuels, pas de composants partagés sur lesquels bâtir les epics 2 à 7 (UX-DR1 à 5, 10, 33 à 36).

**Approach:** Poser la coquille (barre latérale fixe de 232 px, marque, deux entrées, pages vides rédigées), déclarer les jetons de DESIGN.md dans Tailwind 4/shadcn, installer les composants shadcn de base dans `app/src/components/ui`, et fournir le code partagé : Toast « Annuler » 10 s, Toast d'erreur d'enregistrement global, `Skeleton`, règle d'empilement, mise en forme `Intl`. Inclut l'élément différé de 1.1 : test que chaque clé `app.*` utilisée existe dans `i18n/fr.json`, et tests de `t()`.

## Boundaries & Constraints

**Always:**
- Thème clair seulement ; jetons en variables CSS `:root` mappées par `@theme inline` (couleurs DESIGN.md, palette shadcn « neutral » pour les autres) ; rayons `sm/md/lg/full` ; espacements nommés `table-row`, `table-row-compact`, `sidebar`, `side-panel`, `page-gutter` ; typographies `page-title`, `section-title`, `body`, `table`, `numeric`, `label` avec la pile `'Aptos Display'/'Aptos', 'Segoe UI', system-ui, sans-serif` ; `tabular-nums` pour `numeric` et `table`. Aucun `@font-face`, aucun fichier de police servi.
- Routes : `/` redirige vers `/mois` ; `/mois` (« Mois de planification ») et `/etablissement` (« Établissement ») sous un layout commun protégé par `RequireSession` ; toute autre route protégée affiche une page « introuvable » dans la coquille. Lien actif marqué par `aria-current="page"` + style (pas la couleur seule).
- Coquille : `<nav>` latéral fixe 232 px (marque en haut, deux entrées, en bas « Connecté en tant que … » + « Se déconnecter » déplacé depuis l'accueil), `<main>` pleine largeur avec `page-gutter`, titre `<h1>` `page-title` par page ; lien d'évitement « Aller au contenu » premier élément tabulable. L'indicateur d'état du serveur disparaît de l'interface (la route `/api/health` reste).
- Composants `Button`, `Tabs`, `Sheet`, `Dialog`, `AlertDialog`, `Toast` (Sonner, le Toast actuel de shadcn), `Skeleton`, `Combobox` (Popover + Command), `Popover`, `Table`, `Tooltip`, `Badge` dans `app/src/components/ui`, alias `@/` ; Radix gère `Échap` et le retour du focus.
- Empilement (UX-DR10) appliqué par un registre partagé des surcouches : au plus un `Sheet` ouvert ; un `Dialog` jamais au-dessus d'un autre `Dialog` ni d'un `Sheet` ; seul un `AlertDialog` peut s'ouvrir au-dessus d'un `Sheet`. Une ouverture interdite est refusée (la surcouche reste fermée) et signalée par `console.error` en développement.
- `toastUndo({message, onUndo})` : Toast de 10 s avec bouton « Annuler ». Erreur d'enregistrement : `MutationCache.onError` global du `QueryClient` affiche « Enregistrement impossible. Réessayer. » (sauf 401, déjà redirigé) ; aucune donnée du formulaire n'est vidée par ce mécanisme. Annonces par la zone `aria-live` de Sonner.
- `app/src/lib/format.ts` : `formatDate`, `formatTime`, `formatMonth` via `Intl` en `fr-FR`, 24 h, à partir des formats de l'architecture (dates ISO, minutes entières) ; aucune autre mise en forme de date dans la SPA.
- Tous les textes dans `i18n/fr.json` ; plus aucune clé construite dynamiquement (`t(\`app.x.${y}\`)`) sans table explicite de clés.

**Décisions de Julien (2026-11-30) :**
- Marque avant la story 2.1 : libellé « Établissement non configuré », lien vers `/etablissement` ; la story 2.1 le remplacera par le nom (et le logo) de l'établissement.
- États vides : phrase seule, sans bouton — Mois : « Aucun mois de planification. » ; Établissement : « L'établissement n'est pas encore configuré. » Les actions arrivent avec leurs stories.
- Spécification gardée en un seul bloc (~2 300 tokens).

**Never:** contenu métier des pages (listes de mois, onglets Établissement, création de mois) ; réglage du nom/logo (story 2.1) ; thème sombre ; police Aptos servie ; panneau latéral non modal (epic 4) ; lecture de `X-Session-Expires-At` (différé, epic 2) ; modification du serveur hors de ce qui serait nécessaire au contrat (aucune attendue).

## I/O & Edge-Case Matrix

| Scénario | Entrée / État | Résultat attendu | Erreur |
|---|---|---|---|
| Accueil | connecté, ouvre `/` | redirigé vers `/mois`, entrée « Mois de planification » active | — |
| Navigation | clic sur « Établissement » | `/etablissement`, `<h1>` Établissement, état vide rédigé, `aria-current` déplacé | — |
| Non connecté | ouvre `/etablissement` sans session | `/login?next=/etablissement`, puis retour sur `/etablissement` | — |
| Route inconnue | `/xyz` connecté | page « introuvable » dans la coquille, lien vers `/mois` | — |
| Clavier | `Tab` depuis le haut de page | lien d'évitement, marque, entrées, déconnexion, contenu — dans l'ordre de lecture | — |
| Second Sheet | un `Sheet` ouvert, on en demande un autre | refusé, le premier reste seul | `console.error` en dev |
| Alerte sur Sheet | `Sheet` ouvert, `AlertDialog` demandé | ouvert au-dessus ; `Échap` ferme l'alerte et rend le focus au déclencheur dans le `Sheet` | — |
| Annuler | `toastUndo` puis clic « Annuler » avant 10 s | `onUndo` appelé une fois, Toast fermé | après 10 s : Toast disparu, `onUndo` jamais appelé |
| Échec d'enregistrement | une mutation échoue (réseau ou 5xx) | Toast « Enregistrement impossible. Réessayer. », valeurs saisies intactes | 401 : redirection seule, pas de Toast |
| Catalogue | une clé `app.*` utilisée absente de `fr.json` | `npm test` échoue en nommant la clé | — |

</frozen-after-approval>

## Code Map

- `app/src/App.tsx` -- `HomePage` provisoire (santé + déconnexion) à remplacer par le layout ; garder `useUnauthenticatedRedirect` tel quel.
- `app/src/main.tsx` -- `QueryClient` : ajouter `MutationCache({ onError })` et le `<Toaster />` de Sonner.
- `app/src/features/auth/RequireSession.tsx`, `LogoutButton.tsx`, `session.ts` -- réutiliser ; `LogoutButton` passe sur le `Button` shadcn et ses couleurs de jetons (`text-destructive` au lieu de `text-red-700`).
- `app/src/api/client.ts` -- `SessionError`/statut 401 : le filtre du Toast global doit ignorer les 401.
- `app/src/i18n.ts` -- `t()` inchangé ; à tester (imbriqué, clé absente → clé, paramètres, paramètre absent conservé).
- `app/src/index.css` -- seulement `@import 'tailwindcss'` : y poser jetons, `@theme inline`, base.
- `app/vite.config.ts`, `tsconfig.app.json` -- alias `@` → `src` (`resolve.alias` + `paths`) ; Vitest déjà configuré (jsdom, `src/test/setup.ts`, `src/test/http.tsx`).
- `i18n/fr.json` -- supprimer `app.health.*` ; ajouter `app.nav.*`, `app.pages.*`, `app.toast.*`, `app.shell.*`.
- `.github/workflows/ci.yml` -- `npm test` déjà lancé : le test de catalogue y tourne sans nouvelle étape.
- Tests 1.2 qui visent `HomePage` (`RequireSession.test.tsx`, `LogoutButton.test.tsx`, `client.test.tsx`) -- adapter aux nouvelles routes, ne pas affaiblir.

## Tasks & Acceptance

**Execution:**
- [x] `app/package.json` -- `radix-ui`, `class-variance-authority`, `clsx`, `tailwind-merge`, `tw-animate-css`, `sonner`, `cmdk` ; `components.json` shadcn (style new-york, base neutral, alias `@/components`, `@/lib/utils`).
- [x] `app/src/index.css` -- jetons, `@theme inline`, typographies, rayons, espacements nommés.
- [x] `app/src/lib/utils.ts`, `app/src/components/ui/*` -- les douze composants, adaptés aux jetons (`Button` principal = `primary`, rayon `md`).
- [x] `app/src/components/overlay-stack.tsx` -- registre d'empilement ; `Sheet`, `Dialog`, `AlertDialog` de `ui/` s'y inscrivent.
- [x] `app/src/components/toasts.ts` -- `toastUndo`, `toastSaveFailed`.
- [x] `app/src/lib/format.ts` -- formats `Intl`.
- [x] `app/src/features/shell/` -- `AppLayout` (nav, marque, lien d'évitement, compte), `EmptyState`, `NotFoundPage` ; `app/src/features/months/MonthsPage.tsx`, `app/src/features/establishment/EstablishmentPage.tsx`.
- [x] `app/src/App.tsx`, `main.tsx` -- routes imbriquées, `Toaster`, `MutationCache`.
- [x] `i18n/fr.json` -- nouvelles clés, `app.health.*` retiré.
- [x] Tests Vitest -- une ligne de la matrice par test ; `src/i18n.test.ts` (`t()` + toutes les clés `app.*` littérales de `src/**/*.{ts,tsx}` présentes dans `fr.json`, aucune clé dynamique) ; `format.test.ts` ; absence de `@font-face` et de fichier `.woff*/.ttf` dans `src/` et `public/`.

**Acceptance Criteria:**
- Given un clone propre, when `npm run dev` et connexion, then la coquille s'affiche avec ses deux entrées, chaque page vide montre son état rédigé, et la page reste utilisable à 200 % de zoom sur un écran de 1280 px.
- Given la CI, when elle tourne, then oxlint, `tsc`, Vitest, build et contrat passent, et le build ne contient aucun fichier de police.

## Implementation Notes

- Typographies exposées en utilitaires `typo-page-title`, `typo-section-title`, `typo-body`, `typo-table`, `typo-numeric`, `typo-label` (préfixe `typo-` : `tailwind-merge` prendrait `text-page-title` pour une couleur et l'écarterait à côté de `text-primary`). `cn()` connaît les espacements nommés (`extendTailwindMerge`).
- `Button` : variante par défaut `outline` ; `primary` se demande explicitement (un seul bouton principal par écran).
- Empilement : `canOpen` pure ; `Sheet` et `Dialog` seulement au premier niveau ; `AlertDialog` au-dessus de tout sauf d'un autre `AlertDialog`. Registre partagé (`useStackedOpen`) en modes contrôlé et non contrôlé ; `OverlayStackProvider` pour isoler une pile (tests).
- Toast global : `createQueryClient()` (`app/src/query-client.ts`) ; exclusion par `meta.ownErrorMessage` (connexion, déconnexion affichent leur propre message) et pour tout `error.status === 401`. Classe `ApiRequestError(status)` dans `api/client.ts`, à lever dans les `mutationFn`. Le Toast part pour tout échec hors 401, y compris les futurs 422/409 : les formulaires qui affichent ces erreurs dans la ligne devront poser `ownErrorMessage`.
- `toastSaveFailed` a un identifiant fixe : un seul Toast d'échec à la fois.
- `formatTime` : `Intl.NumberFormat` + motifs du catalogue (`app.format.time*`) → « 9 h », « 9 h 30 » ; dates construites en UTC et mises en forme avec `timeZone: 'UTC'`.
- Ajout de `command.tsx` (cmdk), nécessaire au `Combobox`. Règle oxlint `only-export-components` désactivée pour `src/components/**` (variantes et hooks shadcn).
- Test 1.2 adapté : `client.test.tsx` (401 dans l'application) charge la coquille, fait expirer la session puis appelle une route protégée ; l'attente `/login?next=…` est inchangée.
- Vérifié en local : oxlint, `tsc`, Vitest (88 tests, 12 fichiers), build, aucun fichier de police ni `@font-face` dans `dist/`, contrat sans dérive. Contrôles manuels (clavier seul, zoom 200 % à 1280 px) non faits.

## Spec Change Log

## Review Triage Log

| # | Source | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|---|
| 1 | blind, edge, verif | Mode contrôlé : `handleOpenChange(true)` inscrit la surcouche avant l'accord du parent ; si le parent garde `open={false}`, l'entrée fantôme bloque tout `Sheet`/`Dialog` suivant | medium | `overlay-stack.tsx` : `tryOpen` dans `handleOpenChange`, l'effet (deps `desired`) ne se relance pas | patch |
| 2 | edge | `defaultOpen` refusé : `onOpenChange(false)` envoyé mais `internal` reste `true` | low | Effet de refus sans `setInternal(false)` ; correction directe | patch |
| 3 | blind, edge | Ouverture contrôlée refusée jamais retentée quand la surcouche bloquante se ferme | false | Comportement voulu par la spec : « une ouverture interdite est refusée (la surcouche reste fermée) » | rejet |
| 4 | blind, edge | Combobox : `value={option.label}` ; deux options de même libellé (homonymes) partagent sélection et surbrillance | medium | cmdk identifie les éléments par `value` | patch |
| 5 | blind | Combobox sans `aria-controls` | false | `PopoverTrigger` de Radix pose `aria-controls` | rejet |
| 6 | blind, edge | `disabledReason` vide ou non relié au programme | low | Cas improbable ; texte visible dans l'élément | rejet (low) |
| 7 | blind, edge | `formatMonth('2027-02-30')` accepté | low | Le jour est ignoré ; correction directe | patch |
| 8 | edge | Années 0000–0099 refusées par `Date.UTC` | low | Hors usage | rejet (low) |
| 9 | blind, edge | Toast global aussi sur les 4xx métier (409, 422) : message trompeur, en double de l'erreur dans la ligne | medium | `query-client.ts` ne filtre que 401 ; l'intention (epic, matrice) vise « réseau ou serveur », et l'UX prévoit un Toast destructive propre pour les conflits | patch |
| 10 | blind, edge | Mutation qui lève une `Error` simple sur 401 : Toast par-dessus la redirection | low | Convention : les `mutationFn` lèvent `ApiRequestError` ; documentée avec le correctif n° 9 | patch (avec 9) |
| 11 | edge | 401 sans code de session dans une mutation : ni redirection ni Toast | low | Seule la connexion renvoie un 401 hors session, et elle gère son message | rejet (low) |
| 12 | blind | « Réessayer » sans bouton de nouvel essai | low | Texte exact de l'UX (UX-DR33) | rejet (low) |
| 13 | blind, edge | `createQueryClient` écrase un `mutationCache` passé | low | Aucun appelant | rejet (low) |
| 14 | blind | Test 401 sans vérification de la redirection | low | Redirection testée en 1.2 (`client.test.tsx`) | rejet (low) |
| 15 | blind | `document.title` identique sur toutes les pages (WCAG 2.4.2) | medium | `main.tsx` le pose une fois ; `PageTitle` peut le mettre à jour | patch |
| 16 | blind | Focus non déplacé ni annoncé lors d'une navigation interne | medium | Choix d'interaction (focus sur `<h1>` ou annonce) non tranché par l'UX | defer |
| 17 | blind | Anneaux de focus trop pâles (`--ring` gris clair à 50 %) : < 3:1 | medium | `oklch(0.708 0 0)` à 50 % sur blanc ; DESIGN exige ≥ 3:1 pour l'interactif | patch |
| 18 | blind | Exception oxlint trop large (`src/components/**`) | low | Gain faible ; `overlay-stack.tsx` en aurait aussi besoin | rejet (low) |
| 19 | blind | Un `TooltipProvider` par infobulle, délai 0 | low | Composant shadcn standard, encore inutilisé | rejet (low) |
| 20 | blind | `data-slot` et bouton de fermeture incohérents entre wrappers | low | Cosmétique | rejet (low) |
| 21 | blind | Pile par défaut partagée au niveau du module entre tests | low | Aucun test d'application n'ouvre de surcouche | rejet (low) |
| 22 | blind | `ApiRequestError` sans code d'erreur | low | À enrichir quand un formulaire en aura besoin | rejet (low) |
| 23 | edge | Nom d'utilisateur vide : « Connecté en tant que  » | false | La CLI refuse un identifiant vide | rejet |
| 24 | edge | `/mois/xyz` : « Mois de planification » marqué `aria-current` sur la page introuvable | low | `NavLink` sans `end` ; correction directe | patch |
| 25 | verif | Exclusion `ownErrorMessage` (connexion, déconnexion) non testée | medium | Tests d'auth sans `createQueryClient()` ni `Toaster` | patch |
| 26 | verif | Branchement réel de `createQueryClient` et du `Toaster` dans `main.tsx` non testé | medium | Aucun test n'importe `main.tsx` | defer |
| 27 | verif | « Un seul Toast d'échec à la fois » non testé | low | Aucun test de deux échecs | patch |

## Design Notes

Empilement : un contexte React tient la pile des surcouches ouvertes (`{id, kind}`). Les wrappers `Sheet`/`Dialog`/`AlertDialog` de `ui/` appellent `canOpen(kind)` dans leur `onOpenChange(true)` et s'enregistrent tant qu'ils sont ouverts ; la règle est une fonction pure testée seule :

```ts
canOpen('sheet', ['sheet'])        // false
canOpen('alert-dialog', ['sheet']) // true
canOpen('dialog', ['dialog'])      // false
```

## Verification

**Commands:**
- `cd app && npm ci && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `find app/dist -iname '*.woff*' -o -iname '*.ttf' -o -iname '*.otf'` -- aucune sortie.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence.

**Manual checks:**
- Navigation au clavier seul dans la coquille ; zoom 200 % dans Chrome à 1280 px.
