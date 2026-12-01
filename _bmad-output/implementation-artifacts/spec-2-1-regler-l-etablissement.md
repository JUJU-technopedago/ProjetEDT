---
title: 'Story 2.1 : Régler l''établissement'
type: 'feature'
created: '2026-11-30'
status: 'done'
baseline_commit: '94e91d39dfab83b318f05eb3c5a070fead848230'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-emploi-du-temps-2026-11-29/mockups/key-etablissement.html'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** La page Établissement d'un établissement n'est qu'un état vide : rien ne permet de régler le nom, le pays, la zone, le seuil de dépassement ni le logo de l'établissement actif, dont dépendent la marque, les jours fériés (2.6), le contrôle C-6 et les exports (FR-3, FR-4, UX-DR6, UX-DR8, UX-DR16, UX-DR33). La SPA ne réagit pas non plus quand l'accès à l'établissement est retiré en cours de session.

**Approach:** Poser la page Établissement à cinq onglets (onglet dans l'URL, état et résumé calculés par le serveur) et l'onglet Réglages avec enregistrement explicite sur la ligne `establishment` créée en 1.6, l'envoi d'un logo PNG/SVG (SVG converti en PNG) stocké en base, la marque alimentée par ces valeurs, l'entrée sur Réglages tant que le pays n'est pas réglé, et une gestion commune de `404 ETABLISSEMENT_INTROUVABLE` dans la SPA.

## Boundaries & Constraints

**Always:**
- **Décisions (2026-12-01) :** spec réécrite sur l'établissement actif de la story 1.6 (correction de cap) ; un seul bloc ; focus sur le `<h1>` à chaque navigation entre pages (déjà posé en 1.6, `page-focus.ts`), le changement d'onglet garde le focus sur l'onglet.
- **Serveur (hexagonal) :** règles pures dans `domain/establishment.py` (nom 1–80 caractères après nettoyage des espaces, réutilisé par `create-establishment` ; pays dans la liste supportée ; zone obligatoire pour `FR` et seulement pour `FR`, parmi les zones de `calendrier.api.gouv.fr` ; seuil entier 0–100) ; cas d'usage dans `application/establishments.py` ; conversion d'image dans `adapters/images/` (`resvg-py` SVG → PNG, `Pillow` pour valider le PNG ; contrats import-linter « seulement dans `adapters.images` »).
- **Table `establishment`** (migration `0003`, colonnes ajoutées, lignes existantes conservées) : `country_code` (ISO 3166-1 alpha-2, nullable tant que non réglé), `holiday_zone` (nullable), `overtime_threshold_pct` (défaut 0, `CHECK` 0–100), `logo_png` (BLOB nullable), `updated_at` (UTC). Pays supportés : France plus les pays de Nager.Date, figés dans `domain/` ; libellés par `Intl.DisplayNames('fr')`. Un établissement est **réglé** quand son pays l'est.
- **API** (toutes sous `/api/establishments/{establishment_id}` avec `require_establishment`) : `GET …/settings` (`name`, `country_code`, `holiday_zone`, `overtime_threshold_pct`, `has_logo`) ; `PUT …/settings` (remplace nom, pays, zone, seuil, sans le logo) ; `PUT …/logo` (corps binaire, `Content-Type` `image/png` ou `image/svg+xml`, 1 Mo au plus) ; `DELETE …/logo` ; `GET …/logo` (`image/png`, 404 sans logo) ; `GET …/tabs` : pour chaque onglet `{tab, state, summary: {code, params}}`, `state` ∈ `todo|done|warning|blocking`. `GET /api/establishments` ajoute à chaque élément `configured` et `logo_version` (null sans logo, change à chaque envoi). Codes en 422 `{code, params}` : `NOM_ETABLISSEMENT_INVALIDE`, `PAYS_NON_SUPPORTE`, `ZONE_INVALIDE`, `SEUIL_HORS_BORNES`, `LOGO_TROP_LOURD`, `LOGO_FORMAT_REFUSE`. Test d'isolation A/B sur chaque nouvelle route.
- **Logo :** PNG gardé tel quel s'il est valide ; SVG converti en PNG de 256 px de haut (sans ressource externe) ; seul le PNG est stocké. Fichier illisible, autre format ou plus d'1 Mo → refus, logo précédent conservé.
- **Onglets :** `/e/{id}/etablissement?onglet=reglages|types-de-cours|salles|professeurs|jours-feries` (défaut et valeur inconnue → `reglages`) ; barre d'onglets réutilisable `features/establishment/StatusTabs` : icône + libellé + résumé en `typo-label`, état aussi en texte accessible. Réglages : `done` quand l'établissement est réglé (« Alliance de Lyon · France »), sinon `todo` (« À faire ») ; les quatre autres : `todo` avec un état vide rédigé.
- **Formulaire Réglages :** nom, pays (`Combobox` filtrable), zone (France seulement), seuil (« % », entier), logo (aperçu, « Remplacer », « Retirer ») ; « Enregistrer » seul bouton principal, désactivé sans modification ; erreurs du serveur sous le champ, saisie conservée (`meta.ownErrorMessage`) ; succès : Toast « Réglages enregistrés. », marque, liste et onglets rafraîchis.
- **Marque :** nom de l'établissement actif et logo ≤ 32 px de haut s'il existe (`GET …/logo?v={logo_version}`), dans le lien comme dans le menu.
- **Entrée dans un établissement non réglé :** la résolution de `/`, la page de choix et le menu de la marque mènent à `/e/{id}/etablissement?onglet=reglages` au lieu de `/e/{id}/mois`.
- **Accès retiré en cours de session :** toute réponse `404 ETABLISSEMENT_INTROUVABLE` invalide la liste des établissements et ramène à `/` (gestion commune dans `api/client.ts`, comme le 401).
- Textes dans `i18n/fr.json`, codes au registre, `schema.d.ts` régénéré.

**Never:** contenu des onglets Types de cours, Salles, Professeurs, Jours fériés (2.2 à 2.6) ; chargement des jours fériés ; subdivision hors France ; création, suppression ou partage d'établissement dans l'interface (CLI, epic 8) ; validation du seuil côté SPA autre qu'un champ numérique.

## I/O & Edge-Case Matrix

| Scénario | Entrée / État | Résultat attendu | Erreur |
|---|---|---|---|
| Entrée non réglée | établissement 1 sans pays, ouvre `/` | `/e/1/etablissement?onglet=reglages`, Réglages « À faire », marque au nom | — |
| Enregistrer | « Alliance de Lyon », `FR`, `metropole`, 10 | 200, Toast, Réglages `done` « Alliance de Lyon · France » ; `/` → `/e/1/mois` | — |
| Modifier | seuil 15 | même ligne mise à jour, `updated_at` change | — |
| Seuil | 101, -1 ou 12,5 | 422 `SEUIL_HORS_BORNES`, rien n'est écrit, erreur sous le champ | — |
| Zone | `FR` sans zone, ou `DE` avec zone | 422 `ZONE_INVALIDE` | — |
| Pays | `XX` | 422 `PAYS_NON_SUPPORTE` | — |
| Nom | vide, espaces ou > 80 | 422 `NOM_ETABLISSEMENT_INVALIDE` | — |
| Logo PNG | PNG valide de 200 Ko | stocké tel quel, affiché dans la marque | — |
| Logo SVG | SVG valide | PNG de 256 px de haut stocké | SVG illisible → `LOGO_FORMAT_REFUSE` |
| Logo refusé | JPEG, ou PNG de 1,2 Mo | 422 `LOGO_FORMAT_REFUSE` / `LOGO_TROP_LOURD`, logo précédent conservé | — |
| Retirer le logo | `DELETE` | marque sans logo, `GET …/logo` → 404 | — |
| Isolation | compte non rattaché à 2 | toutes les routes `…/2/settings|logo|tabs` → 404 `ETABLISSEMENT_INTROUVABLE` ; établissement 1 inchangé | — |
| Accès retiré | sur `/e/2/etablissement`, accès révoqué, puis enregistrement | 404 → liste rafraîchie, retour à `/` | — |
| Onglet dans l'URL | `?onglet=salles`, rechargement | onglet Salles ouvert, « à faire » | `?onglet=x` → Réglages |

</frozen-after-approval>

## Code Map

- `server/src/edt/adapters/db/models.py` (`EstablishmentRow` : `id`, `name`, `created_at`, `CHECK` nom non vide), `migrations/versions/0002_establishment.py` (modèle de migration) ; nouvelle `0003`, `down_revision="0002"` ; `tests/test_migrations.py` compare migrations et modèles.
- `server/src/edt/adapters/db/repositories.py` -- `SqlEstablishmentRepository` (`get`, `get_for_account`, `list_for_account`…) : ajouter lecture/écriture des réglages et du logo.
- `server/src/edt/application/establishments.py` -- `EstablishmentService` (`create` valide le nom à la main : passer par `domain/establishment.py`), `_sort_key` (tri sans accents) ; `domain/ports.py` (`Establishment`, `EstablishmentRepository`).
- `server/src/edt/web/establishments.py` -- `require_establishment` (pose `request.state.establishment_id`), `EstablishmentResponse`, routeur `/establishments` : y ajouter les sous-routes ou un module voisin inclus dans `web/app.py`.
- `server/src/edt/web/security.py` -- CSP `img-src 'self' data:` : le logo servi par l'API est autorisé.
- `server/src/edt/domain/codes.py`, `i18n/fr.json` -- registre et catalogue (test bidirectionnel).
- `server/pyproject.toml`, `uv.lock` -- `resvg-py`, `pillow` ; contrats import-linter (listes `forbidden`).
- `server/tests/test_establishments.py` -- fixtures et helpers d'isolation A/B (`_ajouter_compte`, rattachements) à réutiliser.
- `app/src/features/establishments/establishments.ts` -- `useEstablishments`, `establishmentPath`, `resolveEstablishment`, `rememberEstablishment` ; `EstablishmentRedirect.tsx`, `ChooseEstablishmentPage.tsx` ; `features/shell/AppLayout.tsx` (`Brand`, menu radio) : cible Réglages si non réglé, logo.
- `app/src/features/establishment/EstablishmentPage.tsx` -- état vide à remplacer par la page à onglets.
- `app/src/api/client.ts` -- middleware 401 (`setUnauthenticatedHandler`) : modèle pour le 404 `ETABLISSEMENT_INTROUVABLE` ; `ApiRequestError(status, body)` dans les `mutationFn` ; `App.tsx` (`useUnauthenticatedRedirect`).
- `app/src/components/ui/tabs.tsx`, `combobox.tsx`, `button.tsx` ; `components/toasts.ts` ; `query-client.ts` (`meta.ownErrorMessage`) ; `lib/format.ts` (ajouter le nom du pays via `Intl.DisplayNames`).
- `app/src/test/http.tsx` (`mockApi`, `LYON`, `NICE`, `renderWithProviders`) ; `features/establishments/establishments.test.tsx`.

## Tasks & Acceptance

**Execution:**
- [x] `server/pyproject.toml`, `uv.lock` -- dépendances et contrats.
- [x] `server/src/edt/domain/establishment.py`, `domain/codes.py`, `i18n/fr.json` -- règles, pays et zones, codes.
- [x] `server/src/edt/adapters/db/` (modèle, dépôt, migration `0003`), `adapters/images/` -- persistance et conversion.
- [x] `server/src/edt/application/establishments.py` -- réglages, logo, état des onglets ; `create` sur la règle du domaine.
- [x] `server/src/edt/web/` -- routes, liste enrichie ; `app/src/api/schema.d.ts` régénéré.
- [x] `app/src/features/establishment/` -- `EstablishmentPage` à onglets, `StatusTabs`, `SettingsForm`, `LogoField`, hooks.
- [x] `app/src/features/establishments/`, `features/shell/AppLayout.tsx`, `api/client.ts`, `App.tsx` -- entrée sur Réglages si non réglé, logo de la marque, 404 commun.
- [x] Tests -- serveur : une ligne de la matrice par test, isolation A/B par route ; SPA : entrée non réglée, enregistrement, erreur sous le champ, onglet dans l'URL, marque et logo, accès retiré.

**Acceptance Criteria:**
- Given une base neuve, un établissement créé par la CLI et un compte rattaché, when `npm run dev` et connexion, then Réglages s'ouvre, l'enregistrement met à jour la marque et l'onglet, et un logo SVG s'affiche dans la barre latérale.
- Given la CI, when elle tourne, then pytest, import-linter, SPA, contrat, image, fumée et restauration passent.

## Implementation Notes

- **Liste des pays :** nouvelle route `GET /api/countries` (pays pris en charge et zones françaises) : la SPA n'avait pas d'autre source.
- **Logo absent :** `GET …/logo` → `404 RESSOURCE_INTROUVABLE` (code existant).
- **Logo envoyé dès le choix du fichier** et retiré dès « Retirer », chacun avec son Toast ; « Enregistrer » ne porte que les autres réglages.
- **Seuil non entier :** le champ accepte un nombre quelconque pour que le serveur réponde `SEUIL_HORS_BORNES` (type `number | null` dans `schema.d.ts`). « 1 Mo » = 1 048 576 octets.
- **SVG :** référence externe, DTD, entités et `@import` refusés (resvg lirait un chemin absolu dans `<image href>`) ; rapport largeur/hauteur plafonné à 16.
- **Onglets :** nom accessible « libellé, état, résumé » (`aria-label`). Codes de résumé `ONGLET_A_FAIRE`, `ONGLET_REGLAGES_FAIT`.
- **Cache :** `Cache-Control: no-store` sur `/api` (middleware de sécurité) : la version `?v=` ne sert qu'à recharger le logo.
- **Contrainte 0002 :** le nom de la contrainte de nom est doublé (`ck_establishment_ck_establishment_name_not_empty`) ; la reconstruction de table de 0003 le conserve.
- **`deploy/smoke-test.sh` :** envoie un logo SVG et le relit en PNG (bibliothèques natives de l'image) ; exécuté en CI seulement.

## Spec Change Log

## Review Triage Log

| # | Source | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|---|
| 1 | blind, edge | `upload_logo` (`async def`) appelle `set_logo` (Pillow, resvg, SQLite) sur la boucle d'évènements | medium | `establishment_settings.py:140-146` ; un rendu lourd bloque toutes les requêtes | patch |
| 2 | blind | Erreur resvg autre que `ValueError` (SVG très étroit, sans taille) → 500 | medium | `logo.py:71` n'attrape que `ValueError` ; sonde de 1 px de haut → largeur arrondie à 0 | patch |
| 3 | edge | Image `data:` intégrée dans un SVG décodée par resvg sans contrôle (bombe de décompression) | medium | `_SAFE_HREF` accepte les images `data:` (PNG, JPEG, GIF, WebP) sans vérifier la taille déclarée | patch |
| 4 | verif | Gardes SVG (`DOCTYPE`/`ENTITY`, `@import`, `url(...)`, `href` sans `xlink:`, rapport > 16) jamais testées | medium | Seul `xlink:href="/etc/passwd"` est testé ; supprimer `_CSS_URL` ou `_FORBIDDEN` laisse la suite verte | patch |
| 5 | blind, edge | Seuil `"10"` ou `true` converti par Pydantic (mode souple) et enregistré | low | `SettingsRequest.overtime_threshold_pct: int \| float \| None` ; correction directe (`StrictInt \| StrictFloat`) | patch |
| 6 | blind | Erreur du serveur conservée sous le champ pendant que l'utilisateur corrige | medium | `failure = refusal(save.error)` ; `save.error` ne s'efface qu'au prochain envoi | patch |
| 7 | blind | Établissement non réglé : changer le nom seul envoie `country_code: null` → « Ce pays n'est pas pris en charge. » | medium | « Enregistrer » actif dès une modification ; message trompeur | patch |
| 8 | blind, edge | Type MIME vide pour un `.svg` → logo valide refusé | medium | `file.type \|\| 'application/octet-stream'` (`establishment-api.ts:98`) ; déduire de l'extension | patch |
| 9 | blind, edge | Formulaire jamais resynchronisé : un autre compte enregistre, la sauvegarde suivante l'écrase sans signe | medium | `useState(() => draftOf(settings))` ; plusieurs comptes par établissement depuis 1.6 | patch |
| 10 | verif | Erreur sous les champs nom, pays, zone (et `aria-invalid` des `Combobox`) non testée | medium | Seul `SEUIL_HORS_BORNES` est testé ; `fakeServer` ne renvoie que ce code | patch |
| 11 | edge | Panneau bloqué sur « Chargement des réglages… » si la liste des établissements échoue | low | Condition d'erreur absente de `SettingsPanel` ; ajout direct d'un état d'erreur | patch |
| 12 | blind | Nom accessible de l'onglet « Réglages, à faire, À faire » (état répété) | low | Résumé `ONGLET_A_FAIRE` identique à l'état ; correction directe | patch |
| 13 | blind, verif | `smoke-test.sh` : continuations de ligne perdues, `tr -d` coupé sur deux lignes | low | Shell valide mais illisible ; correction directe | patch |
| 14 | blind, edge | PNG sous 1 Mo de très grandes dimensions stocké tel quel | low | La spec garde le PNG tel quel ; plafond = nouvelle règle ; navigateurs réduisent à 32 px | rejet (low) |
| 15 | blind | Logo versionné jamais mis en cache (`no-store`), version changée à chaque enregistrement | low | Performance ; exemption du middleware = complexité | rejet (low) |
| 16 | blind | Tests SPA faibles (`size: 0`, `toHaveBeenCalled`), cas « Retirer » en échec, 5xx, `/tabs` en échec | low | Hygiène de test ; chemins d'erreur génériques couverts en 1.3 | rejet (low) |
| 17 | blind, edge | 404 `ETABLISSEMENT_INTROUVABLE` simultanés : redirection répétée | low | `navigate('/')` idempotent | rejet (low) |
| 18 | blind | sprint-status `in-progress`, spec `in-review` | false | Le statut sprint suit l'étape 5 du workflow | rejet |
| 19 | edge | `/tabs` en échec : onglets sans état, sans message | low | Les onglets restent utilisables | rejet (low) |
| 20 | edge | 4xx autre que 422 (413, 409) sans Toast | low | Aucun chemin connu ne les produit (lecture bornée côté serveur) | rejet (low) |
| 21 | blind, edge | Pas de contrôle de taille côté navigateur avant l'envoi | low | Le serveur refuse au-delà d'1 Mo en lisant par morceaux | rejet (low) |

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence après commit.
- `docker build -f deploy/Dockerfile -t edt:local . && deploy/smoke-test.sh edt:local && deploy/restore-test.sh edt:local` -- passe (dépendances natives de l'image).
