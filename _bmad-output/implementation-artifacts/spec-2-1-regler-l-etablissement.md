---
title: 'Story 2.1 : Régler l''établissement'
type: 'feature'
created: '2026-11-30'
status: 'draft'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-emploi-du-temps-2026-11-29/mockups/key-etablissement.html'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** La page Établissement n'est qu'un état vide et la marque affiche « Établissement non configuré » : rien ne permet de saisir le nom, le pays, la zone, le seuil de dépassement ni le logo, dont dépendent la marque, les jours fériés (2.6), le contrôle C-6 et les exports (FR-3, FR-4, UX-DR6, UX-DR8, UX-DR16, UX-DR33).

**Approach:** Poser la page Établissement à cinq onglets (onglet dans l'URL, icône d'état et résumé calculés par le serveur), l'onglet Réglages avec enregistrement explicite dans une table `establishment`, l'envoi d'un logo PNG/SVG (SVG converti en PNG) stocké en base, la marque de la barre latérale alimentée par ces valeurs, et l'ouverture automatique sur Réglages au premier lancement.

## Boundaries & Constraints

**Always:**
- **Serveur (hexagonal) :** règles pures dans `domain/establishment.py` (nom 1–80 caractères après nettoyage des espaces ; pays dans la liste supportée ; zone obligatoire pour `FR` et seulement pour `FR`, parmi les zones de `calendrier.api.gouv.fr` ; seuil entier 0–100) ; cas d'usage `application/establishment.py` ; dépôt SQLAlchemy dans `adapters/db/` ; conversion d'image dans un adaptateur `adapters/images/` (`resvg-py` pour SVG → PNG, `Pillow` pour valider le PNG ; contrats import-linter « seulement dans `adapters.images` »).
- **Table `establishment`** (migration `0002`) : une seule ligne (l'unicité est une règle du cas d'usage, pas du schéma), `name`, `country_code` (ISO 3166-1 alpha-2), `holiday_zone` (nullable), `overtime_threshold_pct` (défaut 0, `CHECK` 0–100), `logo_png` (BLOB nullable), `updated_at` (UTC). Liste des pays supportés : France plus les pays de Nager.Date, figée dans `domain/` ; libellés affichés par `Intl.DisplayNames('fr')`.
- **API** (protégée) : `GET /api/establishment` (`null` tant que rien n'est enregistré, sinon les réglages et `has_logo`) ; `PUT /api/establishment` (crée ou remplace les réglages, sans le logo) ; `PUT /api/establishment/logo` (corps binaire, `Content-Type` `image/png` ou `image/svg+xml`, 1 Mo au plus) ; `DELETE /api/establishment/logo` ; `GET /api/establishment/logo` (`image/png`, 404 sans logo) ; `GET /api/establishment/tabs` : pour chaque onglet, `{tab, state, summary: {code, params}}`, `state` ∈ `todo|done|warning|blocking`. Codes : `NOM_ETABLISSEMENT_INVALIDE`, `PAYS_NON_SUPPORTE`, `ZONE_INVALIDE`, `SEUIL_HORS_BORNES`, `LOGO_TROP_LOURD`, `LOGO_FORMAT_REFUSE`, `ETABLISSEMENT_NON_CONFIGURE` (logo envoyé avant les réglages) — en 422, avec `{code, params}`.
- **Logo :** PNG gardé tel quel s'il est valide ; SVG converti en PNG de 256 px de haut (sans charger de ressource externe) ; seul le PNG est stocké. Fichier illisible, autre format ou plus d'1 Mo → refus, logo précédent conservé.
- **Onglets :** `/etablissement?onglet=reglages|types-de-cours|salles|professeurs|jours-feries` (défaut `reglages`, valeur inconnue → `reglages`) ; barre d'onglets avec état réutilisable (`features/establishment/StatusTabs`) : icône + libellé + résumé en `typo-label` sous le libellé, état aussi en texte accessible. Réglages : `done` quand nom et pays sont enregistrés (résumé « Alliance de Lyon · France »), sinon `todo` (« À faire ») ; les quatre autres onglets : `todo` avec un état vide rédigé (« Arrive avec la gestion des salles. »…).
- **Formulaire Réglages :** champs nom, pays (`Combobox` filtrable), zone (seulement pour la France), seuil (« % », entier), logo (aperçu, « Remplacer », « Retirer ») ; bouton « Enregistrer » (seul bouton principal), désactivé sans modification ; erreurs du serveur sous le champ concerné, saisie conservée ; succès : Toast « Réglages enregistrés. », marque et onglets rafraîchis.
- **Marque :** nom de l'établissement (et logo ≤ 32 px de haut s'il existe) dans la barre latérale ; « Établissement non configuré » tant que `GET /api/establishment` vaut `null`.
- **Premier lancement :** tant que l'établissement n'est pas configuré, `/` mène à `/etablissement?onglet=reglages` (au lieu de `/mois`).
- Textes dans `i18n/fr.json`, nouveaux codes au registre ; `schema.d.ts` régénéré.

**Never:** contenu des onglets Types de cours, Salles, Professeurs, Jours fériés (stories 2.2 à 2.6) ; chargement des jours fériés ; subdivision hors France ; plusieurs établissements ; validation du seuil côté SPA autre qu'un champ numérique (le serveur décide).

## I/O & Edge-Case Matrix

| Scénario | Entrée / État | Résultat attendu | Erreur |
|---|---|---|---|
| Premier lancement | connecté, aucun établissement, ouvre `/` | `/etablissement?onglet=reglages`, Réglages « À faire », marque « Établissement non configuré » | — |
| Enregistrer | nom « Alliance de Lyon », `FR`, `metropole`, seuil 10 | 200, ligne créée, Toast, marque « Alliance de Lyon », Réglages `done` « Alliance de Lyon · France » ; `/` → `/mois` | — |
| Modifier | réglages existants, seuil 15 | même ligne mise à jour | — |
| Seuil hors bornes | 101, -1 ou 12,5 | 422 `SEUIL_HORS_BORNES`, rien n'est écrit, saisie conservée, erreur sous le champ | — |
| Zone | `FR` sans zone, ou `DE` avec zone | 422 `ZONE_INVALIDE` | — |
| Pays | `XX` | 422 `PAYS_NON_SUPPORTE` | — |
| Nom | vide ou espaces, ou > 80 caractères | 422 `NOM_ETABLISSEMENT_INVALIDE` | — |
| Logo PNG | PNG valide de 200 Ko | stocké tel quel, affiché dans la marque (≤ 32 px de haut) | — |
| Logo SVG | SVG valide | converti, PNG de 256 px de haut stocké | SVG illisible → `LOGO_FORMAT_REFUSE` |
| Logo refusé | JPEG, ou PNG de 1,2 Mo | 422 `LOGO_FORMAT_REFUSE` / `LOGO_TROP_LOURD`, logo précédent conservé, message clair | — |
| Logo trop tôt | aucun réglage enregistré | 422 `ETABLISSEMENT_NON_CONFIGURE` | — |
| Retirer le logo | `DELETE` | marque sans logo, `GET …/logo` → 404 | — |
| Onglet dans l'URL | `?onglet=salles`, puis rechargement | onglet Salles ouvert, « à faire » | `?onglet=x` → Réglages |

</frozen-after-approval>

## Open Questions

> **Décisions (2026-12-01)** : 1 → **(b)** `/bmad-correct-course` d'abord (multi-établissements), la 2.1 attend et sera réécrite ensuite ; 2 → **(a)** focus sur le `<h1>` de la nouvelle page ; 3 → **(a)** un seul bloc.

1. **Commercialisation (multi-établissements)** — tu veux vendre le produit à terme (noté en 1.2). Cette story crée la première table métier. Options : (a) **continuer en V1** : une seule ligne `establishment`, sans identifiant de client dans les tables ; le passage à plusieurs établissements se fera plus tard par `/bmad-correct-course` et une migration ; (b) **faire d'abord `/bmad-correct-course`** (PRD, architecture, epics) avant d'écrire les tables de l'epic 2, pour les concevoir multi-établissements dès maintenant ; la story 2.1 attend.
2. **Focus lors d'un changement de page** (différé en 1.3, utile dès maintenant avec la redirection du premier lancement) — options : (a) le focus va sur le titre `<h1>` de la nouvelle page, qui est lu par le lecteur d'écran (le changement d'onglet, lui, garde le focus sur l'onglet, comportement standard) ; (b) le focus reste sur le lien cliqué et le titre de la page est annoncé par une zone `aria-live`.
3. **Taille de la spec (~2 300 tokens)** — options : (a) un seul bloc, comme jusqu'ici ; (b) scinder : 2.1a page à onglets + Réglages + marque + premier lancement, 2.1b logo.

## Code Map

- `server/src/edt/domain/codes.py`, `i18n/fr.json` -- registre et catalogue (test bidirectionnel).
- `server/src/edt/adapters/db/models.py`, `repositories.py`, `migrations/versions/` -- modèles et dépôts existants (`account`, `auth_session`) ; ajouter `0002_establishment` ; `test_migrations.py` compare migrations et modèles ; la sauvegarde avant migration (1.4) s'appliquera à cette migration.
- `server/src/edt/web/app.py` -- routeur `/api` protégé, `error_response`, `ApiError` ; ajouter `web/establishment.py` (routes) et l'inclure.
- `server/src/edt/web/security.py` -- CSP `img-src 'self' data:` : le logo servi par `/api/establishment/logo` est autorisé.
- `server/pyproject.toml` -- `resvg-py`, `pillow` ; contrats import-linter (listes `forbidden` à compléter avec `edt.adapters.images`).
- `app/src/App.tsx` -- route index `Navigate to="/mois"` : la rendre conditionnelle à l'état de l'établissement.
- `app/src/features/shell/AppLayout.tsx` -- marque provisoire (`app.shell.brandUnconfigured`) à alimenter par `GET /api/establishment`.
- `app/src/features/establishment/EstablishmentPage.tsx` -- état vide à remplacer par la page à onglets.
- `app/src/components/ui/tabs.tsx`, `combobox.tsx`, `button.tsx`, `toasts.ts` -- composants de 1.3 à réutiliser ; `query-client.ts` : formulaire Réglages avec ses propres erreurs → `meta: { ownErrorMessage: true }` pour les 422 (le Toast global ne couvre que réseau et 5xx).
- `app/src/api/client.ts` -- `ApiRequestError(status, body)` à lever dans les `mutationFn`.
- `app/src/lib/format.ts` -- formats `Intl` ; ajouter le nom du pays via `Intl.DisplayNames`.

## Tasks & Acceptance

**Execution:**
- [ ] `server/pyproject.toml`, `uv.lock` -- dépendances et contrats.
- [ ] `server/src/edt/domain/establishment.py`, `domain/codes.py`, `i18n/fr.json` -- règles, pays et zones, codes.
- [ ] `server/src/edt/adapters/db/` (modèle, dépôt, migration `0002`), `adapters/images/` -- persistance et conversion.
- [ ] `server/src/edt/application/establishment.py` -- lire, enregistrer, logo, état des onglets.
- [ ] `server/src/edt/web/establishment.py`, `app.py` -- routes ; `app/src/api/schema.d.ts` régénéré.
- [ ] `app/src/features/establishment/` -- `EstablishmentPage` à onglets, `StatusTabs`, `SettingsForm`, `LogoField`, hooks de requêtes.
- [ ] `app/src/features/shell/AppLayout.tsx`, `app/src/App.tsx` -- marque et premier lancement.
- [ ] Tests -- serveur : une ligne de la matrice par test (règles pures, API) ; SPA : premier lancement, enregistrement, erreur sous le champ, onglet dans l'URL, marque.

**Acceptance Criteria:**
- Given un clone propre, when `npm run dev` et connexion sur une base neuve, then la page Réglages s'ouvre, l'enregistrement met à jour la marque et l'onglet, et un logo SVG s'affiche dans la barre latérale.
- Given la CI, when elle tourne, then pytest, import-linter, SPA, contrat, image, fumée et restauration passent.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence.
- `docker build -f deploy/Dockerfile -t edt:local . && deploy/smoke-test.sh edt:local && deploy/restore-test.sh edt:local` -- passe (dépendances natives de l'image).
