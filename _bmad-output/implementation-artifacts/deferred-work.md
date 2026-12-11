- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-initialiser-le-depot-le-squelette-et-la-ci.md`
  summary: Vérifier en CI que chaque clé `app.*` utilisée par la SPA existe dans `i18n/fr.json`, et tester `t()` (recherche imbriquée, clé absente, paramètres).
  evidence: La SPA n'a aucun lanceur de tests ; une clé renommée dans `fr.json` s'afficherait brute avec une CI verte. À traiter avec la story 1.3 (premiers textes de la coquille), par exemple avec Vitest.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-initialiser-le-depot-le-squelette-et-la-ci.md`
  summary: Rendre les contrats import-linter `ortools` et `sqlalchemy` robustes aux nouveaux paquets (aujourd'hui, les modules sources sont listés à la main).
  evidence: Un nouveau paquet `edt.adapters.x` ou `edt.x` ne serait soumis à aucune interdiction ; à revoir à l'arrivée de SQLAlchemy (1.2) ou d'OR-Tools (4.2).
- source_spec: `_bmad-output/implementation-artifacts/spec-1-2-se-connecter-avec-le-compte-unique.md`
  summary: Préparer la commercialisation : plusieurs utilisateurs et rôles, plusieurs établissements clients isolés, double authentification, récupération du mot de passe par courriel, journal d'audit des connexions.
  evidence: Julien veut commercialiser le produit à terme (2026-11-29) ; le PRD V1 prévoit un seul compte et un seul établissement. Changement de périmètre à traiter par `/bmad-correct-course` (PRD, architecture, epics). La story 1.2 garde un schéma qui accepte plusieurs comptes. **Traité le 2026-12-01** : `planning-artifacts/sprint-change-proposal-2026-12-01.md` (story 1.6, AD-19, epic 8).
- source_spec: `_bmad-output/implementation-artifacts/spec-1-2-se-connecter-avec-le-compte-unique.md`
  summary: Story 1.4 : embarquer les migrations dans le paquet (ou l'image) et résoudre `EDT_DATABASE_PATH` et les migrations sans chemin relatif aux sources ; déclarer Caddy comme proxy fiable (`X-Forwarded-For`) pour la limitation par IP ; vérifier que Caddy conserve `Host` (anti-CSRF) ; HSTS et CSP complète.
  evidence: `engine.py` utilise `Path(__file__).parents[4] / "migrations"` et `config.py` `parents[2] / "data"` ; l'anti-CSRF compare `Origin` à `Host` ; la limitation lit l'adresse du client TCP.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-2-se-connecter-avec-le-compte-unique.md`
  summary: `edt create-account --reset` : remplacer le mot de passe et supprimer les sessions dans une seule transaction.
  evidence: Deux écritures séparées dans `AuthService.reset_password` ; une panne entre les deux laisse les anciennes sessions ouvertes.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-2-se-connecter-avec-le-compte-unique.md`
  summary: Rendre le test « toute route /api exige une session » indépendant du schéma OpenAPI.
  evidence: Le test parcourt `app.openapi()` ; une route `include_in_schema=False` y échapperait. FastAPI 0.165 ne liste pas les routes `/api` dans `app.routes`.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-2-se-connecter-avec-le-compte-unique.md`
  summary: Lire `X-Session-Expires-At` dans la SPA pour prévenir avant l'expiration et signaler les saisies non enregistrées (EXPERIENCE.md, « Session expirée »).
  evidence: Le serveur envoie l'échéance, aucun code SPA ne la lit ; utile dès les premières saisies (epic 2).
- source_spec: `_bmad-output/implementation-artifacts/spec-1-3-coquille-de-l-application-et-fondations-visuelles.md`
  summary: Gérer le focus et l'annonce lors d'une navigation interne (focus sur le `<h1>` ou `<main>`, ou annonce `aria-live` du titre de la page).
  evidence: Après un clic dans la barre latérale, le focus reste sur le lien et rien n'est annoncé au lecteur d'écran ; l'UX ne tranche pas le motif. À décider avant les pages à onglets (epic 2). **Tranché le 2026-12-01** : focus sur le `<h1>` de la nouvelle page (le changement d'onglet garde le focus sur l'onglet) ; à réaliser dans la story 2.1.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-3-coquille-de-l-application-et-fondations-visuelles.md`
  summary: Tester le branchement réel de `createQueryClient()` et du `<Toaster />` dans `main.tsx` (par exemple via un composant `AppProviders` exporté, partagé par `main.tsx` et un test).
  evidence: Aucun test n'importe `main.tsx` ; revenir à `new QueryClient()` ou retirer le `Toaster` ne casserait aucun test, et les Toasts « Annuler » et d'échec disparaîtraient en silence.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-4-mettre-l-application-en-ligne-en-https.md`
  summary: Vérifier en CI le comportement HTTPS de Caddy (HSTS, absence d'en-tête `Server`, redirection HTTP → HTTPS) en faisant passer de vraies requêtes, par exemple avec `tls internal` dans une surcharge de test.
  evidence: La CI ne fait que `caddy validate` et `docker compose config` ; supprimer la ligne HSTS ou `-Server` laisserait la CI verte.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-5-sauvegarder-chaque-jour-et-savoir-restaurer.md`
  summary: Protéger les sauvegardes distantes contre un serveur compromis (versionnage ou verrouillage d'objets côté fournisseur, clé du serveur sans droit de suppression définitive) et le documenter.
  evidence: La clé S3 du serveur a le droit de supprimer (purge) : qui prend le serveur peut effacer toutes les copies.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-5-sauvegarder-chaque-jour-et-savoir-restaurer.md`
  summary: Ajouter une vérification de sauvegarde sans installation (`edt backup verify` / `deploy/restore --verify` : téléchargement, déchiffrement avec la clé hors ligne, sha256, `integrity_check`, révision) pour des exercices de restauration réguliers.
  evidence: Rien ne permet de vérifier qu'une copie de production se restaure, ni qu'une clé privée est la bonne, avant d'en avoir besoin.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-5-sauvegarder-chaque-jour-et-savoir-restaurer.md`
  summary: Vérifier dans `restore-test.sh` que `docker compose stop backup` se termine proprement (code de sortie 0, bien avant le délai), preuve du gestionnaire SIGTERM du démon.
  evidence: Sans ce gestionnaire, chaque arrêt attend ~10 s puis tue le démon (SIGKILL) ; aucun test ne le verrait.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-6-acceder-a-un-ou-plusieurs-etablissements.md`
  summary: Gestion partagée de `404 ETABLISSEMENT_INTROUVABLE` dans la SPA (invalider la liste des établissements et revenir à `/`) dès les premières routes métier (story 2.1).
  evidence: La liste est en cache 60 s (`staleTime`) ; un accès retiré pendant la session garde la coquille de l'établissement, et les futures routes `/api/establishments/{id}/…` répondront 404 sans traitement commun. **Traité en story 2.1** (gestionnaire commun dans `api/client.ts`).

- source_spec: `_bmad-output/implementation-artifacts/spec-2-2-gerer-les-salles.md`
  summary: Tester en concurrence le verrou d'écriture `_lock_for_write` des salles (rename et restore simultanés sur la même salle).
  evidence: Non vérifié (medium si vrai) : tous les tests de `test_rooms.py` sont séquentiels ; supprimer `_lock_for_write` dans `restore` laisse la suite verte. À trancher par un test à deux fils synchronisés par `threading.Barrier`, sur le modèle de `test_auth_service.py`.
- source_spec: `_bmad-output/implementation-artifacts/spec-2-4-gerer-les-professeurs-et-leurs-niveaux.md`
  summary: Après Archiver, Réactiver ou Supprimer, la ligne disparaît et le focus clavier tombe sur `<body>` dans `EditableTable` ; il devrait aller à une ligne voisine ou au bouton d'ajout.
  evidence: Aucun déplacement de focus après retrait d'une ligne dans `EditableTable.tsx` (comportement déjà présent pour les salles).
- source_spec: `_bmad-output/implementation-artifacts/spec-2-4-gerer-les-professeurs-et-leurs-niveaux.md`
  summary: `edt teachers anonymize` ne touche pas les sauvegardes distantes ni les copies pré-migration : le nom y reste jusqu'à leur purge ; à documenter ou traiter (rétention, RGPD).
  evidence: Sauvegardes chiffrées et copies `pre-migration-*` conservées telles quelles (stories 1.4/1.5).
- source_spec: `_bmad-output/implementation-artifacts/spec-2-5-saisir-les-indisponibilites-recurrentes-sur-une-grille.md`
  summary: Réglage d'établissement « Pas de saisie des horaires » (`time_step_minutes`, 30 min ou 1 h, 30 par défaut) dans l'onglet Réglages, appliqué à la grille des indisponibilités (15 lignes à 1 h) et aux heures des absences (2.7) ; passage à 1 h refusé (`PAS_HORAIRE_INCOMPATIBLE`, nombre de professeurs) tant qu'une plage n'est pas alignée sur l'heure, sans arrondi silencieux ; valeur hors {30, 60} refusée (`PAS_HORAIRE_INVALIDE`).
  evidence: Décision de Julien du 2026-12-06 ; séparé de la 2.5 pour tenir la taille de spec. À faire après la 2.5 et avant la 2.7.
- source_spec: `_bmad-output/implementation-artifacts/spec-2-6-charger-et-corriger-les-jours-feries.md`
  summary: Jours fériés régionaux : généraliser la zone française en région ISO 3166-2 (DE-BY, ES-CT, US-CA, CA-QC, AU-NSW…) choisie dans Réglages, chargée par python-holidays (`subdiv`).
  evidence: Décision de Julien du 2026-12-06 : story à part, juste après la 2.6 ; les fêtes locales s'ajoutent à la main en attendant.
- source_spec: `_bmad-output/implementation-artifacts/spec-2-6-charger-et-corriger-les-jours-feries.md`
  summary: Jours travaillés exceptionnels (samedis ou dimanches travaillés en Chine, 调休), chargés depuis la source et corrigeables, pris en compte par la génération.
  evidence: Décision de Julien du 2026-12-06 : story à part, avant l'epic 4 ; Nager.Date ne les donne pas, python-holidays les a jusqu'en 2026 au moins (notice gov.cn publiée début novembre).
- source_spec: `_bmad-output/implementation-artifacts/spec-2-6-charger-et-corriger-les-jours-feries.md`
  summary: Férié décalé au dernier moment (Aïd confirmé la veille) dans un mois déjà créé ou généré : corriger dans « Fériés et rattrapages » et proposer le déplacement des séances touchées.
  evidence: Un mois copie les fériés à sa création et l'établissement ne le modifie jamais (AD-12, autonomie des mois) ; besoin soulevé par Julien le 2026-12-06 ; relève des epics 3 et 7.

- source_spec: `_bmad-output/implementation-artifacts/spec-2-7-saisir-les-conges-et-les-absences-d-un-professeur.md`
  summary: Vérifier dans un vrai navigateur que le Toast « Annuler » reste cliquable au-dessus d'un `Sheet` modal (règle `[data-sonner-toaster] { pointer-events: auto }` de `index.css`).
  evidence: Le test jsdom passe avec `pointerEventsCheck: 0`, car jsdom ne lit pas `index.css` ; aucun banc e2e ou navigateur n'existe encore dans le dépôt.

- source_spec: `_bmad-output/implementation-artifacts/spec-2-10-gerer-les-jours-travailles-exceptionnels.md`
  summary: Tester la règle « le férié l'emporte » de l'adaptateur python-holidays quand une même date est à la fois fériée et dans `weekend_workdays` (instance simulée).
  evidence: Sans le filtre `day not in taken`, le chargement casserait sur `uq_holiday_load_id` ; aucune paire réelle connue, donc aucun test actuel ne l'exerce.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-1-creer-un-mois-et-ses-sessions.md`
  summary: Story à créer dans l'epic 3 — ajouter ou retirer une session dans un mois déjà créé (avec la copie des horaires de son type de cours), et supprimer un mois en préparation.
  evidence: Décision 4B de Julien (2026-12-11) lors de la planification de la 3.1 : aucune story ne permettait de rattraper une session oubliée ; la 3.1 exige au moins une session à la création.

- source_spec: `_bmad-output/implementation-artifacts/spec-3-1-creer-un-mois-et-ses-sessions.md`
  summary: Tester (et au besoin resserrer) la création d'un mois face aux écritures concurrentes — branche `except IntegrityError` de `SqlMonthRepository.create` (409 attendu), professeur archivé ou type de cours supprimé entre l'instantané et l'écriture (lus hors du verrou).
  evidence: maybe-false, medium si vrai. `_lock_for_write` sérialise les écritures et la course n'a pas été démontrée ; un test unitaire du dépôt avec un mois déjà présent, et un test d'archivage entre lecture et écriture, trancheraient.
