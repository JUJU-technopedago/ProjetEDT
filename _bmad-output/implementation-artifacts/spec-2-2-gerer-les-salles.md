---
title: 'Story 2.2 : Gérer les salles'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_commit: 'f6fb84a53295e0a2d538721be516922f4a254b93'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** L'onglet Salles de la page Établissement n'affiche qu'un état vide : le Responsable planning ne peut pas déclarer les salles de l'établissement actif, alors que la création d'un mois (Epic 3) en exige au moins une (FR-1, UX-DR11, UX-DR33).

**Approach:** Ajouter la table `room` (nom seul, unique dans l'établissement), son API sous l'établissement actif avec une restauration serveur pour « Annuler » (AD-17), et l'onglet Salles en tableau éditable « comme Excel ». Ce tableau est construit pour être réutilisé par les Types de cours (2.3) et les Professeurs (2.4).

## Boundaries & Constraints

**Always:**
- **Décisions (2026-12-05) :** unicité du nom **insensible à la casse et aux accents** (« salle 1 » refusé si « Salle 1 » existe), même comparaison que le tri des établissements ; salles affichées en **ordre alphabétique naturel** (« Salle 2 » avant « Salle 10 ») renvoyé par le serveur, une ligne ajoutée ou renommée gardant sa place jusqu'au prochain affichage de l'onglet (pas de saut pendant la saisie) ; une suppression confirmée offre aussi le Toast « Annuler » (recréation avec le même id).
- **Serveur (hexagonal) :** règle du nom dans `domain/rooms.py` (espaces de bord retirés, 1–40 caractères) ; cas d'usage dans `application/rooms.py` ; dépôt SQL dans `adapters/db/` ; routes dans `web/rooms.py`, toutes avec `require_establishment`.
- **Table `room`** (migration `0004`) : `id`, `establishment_id` (non nul, FK), `name`, `created_at`, `updated_at` (UTC) ; unicité du nom par établissement.
- **API** sous `/api/establishments/{establishment_id}/rooms` : `GET` (liste nue `{id, name}`), `POST {name}` (201), `PUT /{room_id} {name}`, `DELETE /{room_id}` (204), `POST /{room_id}/restore {expected, previous}` : chaque champ vaut `{name}` ou `null` (absent). Si l'état actuel est `expected`, le serveur rétablit `previous` (supprime la salle si `previous` est null, la recrée **avec le même id** si `expected` est null) ; sinon, ou si `previous` est devenu impossible, 422 `ANNULATION_IMPOSSIBLE`. Salle d'un autre établissement ou inconnue → 404 `RESSOURCE_INTROUVABLE`.
- **Codes :** `NOM_SALLE_INVALIDE`, `NOM_SALLE_DEJA_UTILISE`, `ANNULATION_IMPOSSIBLE` (générique, réutilisé par 2.3–2.5), `ONGLET_SALLES_FAIT {count}`. Onglet Salles : `done` « 4 salles » dès une salle, sinon `todo`.
- **Tableau éditable :** composant générique sur les colonnes (cellule texte seulement en 2.2) : `Tab` cellule suivante, `Entrée` valide et ouvre une ligne vide, `Échap` annule la ligne, quitter la ligne l'enregistre ; « ✓ Enregistré » sur la ligne ; ligne refusée gardée en édition avec l'erreur sous la cellule (`aria-invalid`, `aria-describedby`) ; erreur réseau : Toast « Enregistrement impossible. Réessayer. », saisie conservée ; chargement en `Skeleton` de lignes ; « Ajouter une salle » sous le tableau ; état vide « Aucune salle. Ajouter une salle. ».
- **Annuler :** chaque création, renommage ou suppression réussi affiche `toastUndo` (10 s), qui appelle `restore` ; un refus affiche son libellé en Toast.
- **Suppression :** bouton « Supprimer » en fin de ligne (icône, nom accessible « Supprimer Salle 3 ») → `AlertDialog` « Supprimer la salle Salle 3 ? » → `DELETE`.
- Après chaque écriture : liste des salles et onglets (`tabsQueryKey`) invalidés. Test d'isolation A/B sur chaque route. Textes dans `i18n/fr.json`, `schema.d.ts` régénéré.

**Never:** avertissement « salle utilisée dans un planning » (4.5) ; capacité, équipement ou autre attribut de salle ; tri ou filtre dans le tableau ; envoi différé (l'écriture part tout de suite, l'annulation est une seconde requête).

## I/O & Edge-Case Matrix

| Scénario | Entrée / État | Résultat attendu | Erreur |
|---|---|---|---|
| Ajouter | « Salle 1 » + `Entrée` | 201, « ✓ Enregistré », nouvelle ligne vide en édition, onglet « 1 salle » | — |
| Nom vide | « ␣␣ » + `Entrée` | ligne gardée en édition, erreur sous la cellule | 422 `NOM_SALLE_INVALIDE` |
| Doublon | « Salle 1 » existe, saisie « Salle 1 » | idem | 422 `NOM_SALLE_DEJA_UTILISE` |
| Ligne vide quittée | ligne neuve jamais remplie | ligne retirée, aucune requête | — |
| Échap | renommage en cours | nom d'origine rétabli, aucune requête | — |
| Annuler un ajout | `restore {expected:{Salle 1}, previous:null}` | salle supprimée | — |
| Annuler un renommage | « Salle 1 » → « A » puis Annuler | « Salle 1 » rétablie | renommée entre-temps → `ANNULATION_IMPOSSIBLE` |
| Annuler une suppression | `restore {expected:null, previous:{Salle 3}}` | Salle 3 recréée, même id | nom repris entre-temps → `ANNULATION_IMPOSSIBLE` |
| Isolation | compte non rattaché à 2 | toutes les routes `…/2/rooms…` → 404 `ETABLISSEMENT_INTROUVABLE` | — |
| Salle d'un autre établissement | `PUT …/1/rooms/{id de 2}` | 404 `RESSOURCE_INTROUVABLE`, rien n'est modifié | — |

</frozen-after-approval>

## Code Map

- `server/src/edt/adapters/db/models.py` (`Base`, `EstablishmentRow` l.78, `UTCDateTime`) ; migration modèle `migrations/versions/0003_establishment_settings.py` → nouvelle `0004_room.py`, `down_revision="0003"` ; `tests/test_migrations.py` compare migrations et modèles.
- `server/tests/test_establishments.py` l.20-37 -- garde-fou `establishment_id` : `room` doit le passer sans dispense.
- `server/src/edt/adapters/db/repositories.py` -- modèle `SqlEstablishmentRepository` (l.127) : `__init__(session_factory)`, une transaction `with self._sf.begin()` par méthode ; chaque méthode reçoit `establishment_id`. Le compare-and-set de `restore` tient dans **une seule** transaction.
- `server/src/edt/domain/ports.py` -- dataclasses `frozen, slots` et `Protocol` : ajouter `Room`, `RoomRepository`. `domain/establishment.py` : `EstablishmentRuleError` (l.54) réutilisée, `tab_statuses` (l.146) et `TAB_ROOMS` : prendre le nombre de salles.
- `server/src/edt/application/establishments.py` l.181 (`tabs`) -- passer le nombre de salles ; `_sort_key` (comparaison sans casse ni accents) : la sortir vers `domain/` pour l'unicité du nom ; tri naturel (segments numériques comparés en nombres) ajouté à côté. L'unicité est vérifiée par le domaine/l'application sur la clé normalisée (colonne `name_key` unique par établissement, recommandé, pour tenir sous accès concurrent).
- `server/src/edt/web/establishment_settings.py` -- modèle de routeur : `APIRouter(prefix="/establishments/{establishment_id}")`, alias `Active`/`Service`, `_rule_error` ; `web/app.py` l.71-74 (inclusion) et l.123-135 (construction des services dans `application.state`). Journal : `establishment_id` automatique via `Active`.
- `server/src/edt/domain/codes.py`, `i18n/fr.json` -- codes groupés sous un commentaire « Story 2.2 » ; `tests/test_codes_catalogue.py`.
- `server/tests/conftest.py` (`auth_client`, `query`, `execute`), `test_establishments.py` (`_ajouter_compte`, `_rattacher`, `_client_de`, `_introuvable`), `test_establishment_settings.py` (`lyon`, `_refus`).
- `app/src/features/establishment/EstablishmentPage.tsx` -- retirer `salles` de `EMPTY_TEXTS` (l.24-28), ajouter `<TabsContent value="salles">` ; `establishment-api.ts` (`tabsQueryKey`, `refusal()`).
- `app/src/components/toasts.ts` (`toastUndo`, `toastSaveFailed`) ; `components/ui/table.tsx`, `alert-dialog.tsx`, `skeleton.tsx`, `button.tsx` ; ajouter `components/ui/input.tsx` (shadcn). Aucun tableau éditable existant.
- `app/src/test/http.tsx` (`mockApi`, `apiError`, `noContent`, `renderWithProviders`) ; `components/toasts.test.tsx`.

## Tasks & Acceptance

**Execution:**
- [x] `server/src/edt/domain/` (`rooms.py`, `ports.py`, `codes.py`, `establishment.py`), `i18n/fr.json` -- règle du nom, ports, codes, résumé de l'onglet.
- [x] `server/src/edt/adapters/db/` -- `RoomRow`, `SqlRoomRepository`, migration `0004`.
- [x] `server/src/edt/application/rooms.py`, `application/establishments.py` -- cas d'usage et `restore` ; nombre de salles dans `tabs`.
- [x] `server/src/edt/web/rooms.py`, `web/app.py` ; `app/src/api/schema.d.ts` régénéré.
- [x] `app/src/components/ui/input.tsx`, `app/src/features/establishment/` (`EditableTable` générique, `RoomsPanel`, `rooms-api.ts`), `EstablishmentPage.tsx`.
- [x] Tests -- serveur : une ligne de la matrice par test, isolation A/B par route, `restore` dans les trois cas et ses refus ; SPA : état vide, `Entrée`/`Tab`/`Échap`/sortie de ligne, erreur sous la cellule, Annuler, suppression confirmée.

**Acceptance Criteria:**
- Given un établissement réglé, when j'ouvre `?onglet=salles` et saisis trois salles au clavier seul, then elles sont enregistrées, l'onglet passe à « ✓ 3 salles » et un rechargement les réaffiche.
- Given la CI, when elle tourne, then pytest, import-linter, SPA, contrat, image, fumée et restauration passent.

## Implementation Notes

- **`restore`** : `expected` et `previous` tous deux nuls → `ANNULATION_IMPOSSIBLE` ; annuler sur une salle supprimée entre-temps → `ANNULATION_IMPOSSIBLE` (pas 404). Recréation au même id limitée aux ids déjà attribués (`sqlite_sequence`, table en `AUTOINCREMENT`).
- **Compare-and-set** : chaque écriture prend d'abord le verrou d'écriture SQLite (`_lock_for_write`) ; test de concurrence reporté (`deferred-work.md`).
- **Comparaison des noms** : `domain/text.py` (`fold`, `natural_key`) remplace `_sort_key` ; colonne `name_key` unique par établissement.
- **i18n** : `t()` gère `{count, plural, one {…} other {…}}` (onglet « 1 salle » / « 4 salles »).
- **Tableau éditable** : focus ramené sur la cellule refusée seulement après `Entrée` ; saisie tapée pendant un envoi conservée (reportée dans la ligne neuve suivante) ; « Supprimer » abandonne le brouillon de la ligne sans l'enregistrer.

## Spec Change Log

## Review Triage Log

| # | Source | Constat | Verdict | Preuve | Route |
|---|---|---|---|---|---|
| 1 | blind, edge | Supprimer une ligne modifiée : le blur vers l'`AlertDialog` enregistre d'abord le renommage (deux Toasts, Annuler rétablit le nom intermédiaire) ; brouillon/erreur réapparaissent sur la salle recréée au même id ; un 422 tire le focus hors du dialogue | medium | `handleRowBlur` (`EditableTable.tsx:226`) : `relatedTarget` dans le portail du dialogue, hors de la ligne → `save` | patch |
| 2 | edge | Ligne refusée puis clic ailleurs : chaque blur renvoie la requête et ramène le focus, piège clavier/souris | medium | `requestFocus` dans le `catch` de `save` quel que soit le déclencheur | patch |
| 3 | blind, edge | Saisie tapée pendant l'envoi (« Salle 1⏎Salle 2⏎ » rapide) effacée au retour du serveur | medium | `forget(drafts, key)` au succès sans comparer au brouillon envoyé ; ligne neuve rouverte seulement après la réponse | patch |
| 4 | edge | Nom fait d'un chiffre non décimal (« ፩ ») : `natural_key` lève `ValueError`, `GET /rooms` en 500 pour toujours | medium | Reproduit : `natural_key('፩')` → `ValueError` (`isdigit` vrai, `int` refuse) | patch |
| 5 | blind | Tout 4xx non-422 (401…) jette la saisie ; seul le 404 « ligne disparue » est visé | low | Branche `error.status < 500` de `save` ; correction directe | patch |
| 6 | edge | Relecture en échec avec données en cache : le tableau est démonté (« indisponibles »), brouillons perdus | low | `rooms.isError` testé avant `rooms.data` (`RoomsPanel.tsx:88`) ; correction directe | patch |
| 7 | blind | « ✓ Enregistré » : `role="status"` inséré avec son texte, souvent non annoncé | low | `EditableTable.tsx:243` ; région permanente = correction directe | patch |
| 8 | blind | `tab_statuses(…, room_count=0)` : un appelant oublieux affiche « à faire » sans erreur | low | Défaut silencieux ; paramètre nommé obligatoire = correction directe | patch |
| 9 | verif, blind | Tests SPA manquants : renommage en 404, renommage sans changement sans Toast, suppression d'une ligne modifiée | low | Aucun `server.next` autre que `'network'` ; garde `room.name !== previous.name` non épinglée | patch |
| 10 | verif, blind | Verrou d'écriture (`_lock_for_write`) jamais testé en concurrence | medium (non vérifié) | Tests séquentiels seulement ; course improbable avec un utilisateur par établissement | defer |
| 11 | blind, edge | Un compte peut recréer, par requête forgée, un id supprimé dans un autre établissement (Annuler de l'autre échoue) | low | Seul `sqlite_sequence` borne l'id ; aucun parcours normal ne l'atteint, aucune fuite ; correctif = table de pierres tombales | rejet (low) |
| 12 | blind | `restore` ne vérifie pas que `previous` est le nom supprimé | low | Requête forgée dans son propre établissement seulement, sans effet hors de celui-ci | rejet (low) |
| 13 | blind, edge | Toute `IntegrityError` devient « nom déjà utilisé » (FK si établissement supprimé en parallèle) | low | Suppression d'établissement par la CLI seulement ; tri des contraintes = complexité | rejet (low) |
| 14 | edge | `Échap` pendant la création en vol : salle créée quand même, erreur périmée possible | low | Fenêtre de quelques ms ; la salle créée offre « Annuler » ; garde = drapeau supplémentaire | rejet (low) |
| 15 | edge | `room_id` ≥ 2⁶³ → 500 au lieu de 404 | low | Requête forgée ; même cas que `establishment_id` existant | rejet (low) |
| 16 | edge | Caractères invisibles ou espaces internes doublés acceptés | low | Nouvelle règle de nom ; hors usage courant | rejet (low) |
| 17 | blind | Pas de `maxLength` côté SPA, longueur en points de code non normalisés | false | La spec interdit à la SPA d'évaluer une règle ; le serveur refuse avec un code | rejet |
| 18 | blind | Pluriel de `t()` plus étroit qu'ICU (`=0`, paramètre dans une forme) | low | Aucun texte actuel ne l'utilise | rejet (low) |
| 19 | edge | `EditableTable` sans colonne plante | false | Aucun appelant ne passe une liste vide ; échec bruyant attendu | rejet |
| 20 | blind | Pas de bouton « Réessayer » au chargement des salles | low | Ajout d'interface ; rechargement de la page suffit | rejet (low) |
| 21 | blind | Tests serveur trouvant l'onglet Salles par position `[2]` | low | `TABS` fixe dans le domaine | rejet (low) |

## Verification

**Commands:**
- `cd server && uv sync --locked && uv run pytest && uv run lint-imports` -- tout passe.
- `cd app && npm run lint && npm run typecheck && npm test && npm run build` -- tout passe.
- `npm --prefix app run gen:api && git diff --exit-code app/src/api/schema.d.ts` -- aucune différence.
