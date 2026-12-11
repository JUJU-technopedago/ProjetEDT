---
status: final
stepsCompleted: [1, 2, 3, 4]
inputDocuments:
  - _bmad-output/planning-artifacts/prds/prd-emploi-du-temps-2026-11-29/prd.md
  - _bmad-output/planning-artifacts/prds/prd-emploi-du-temps-2026-11-29/addendum.md
  - _bmad-output/planning-artifacts/architecture/architecture-emploi-du-temps-2026-11-29/ARCHITECTURE-SPINE.md
  - _bmad-output/planning-artifacts/ux-designs/ux-emploi-du-temps-2026-11-29/DESIGN.md
  - _bmad-output/planning-artifacts/ux-designs/ux-emploi-du-temps-2026-11-29/EXPERIENCE.md
---

# emploi du temps - Epic Breakdown

## Overview

Ce document découpe en epics et en stories les exigences du PRD, du contrat UX (DESIGN.md + EXPERIENCE.md) et de l'architecture (AD-1 à AD-18), pour que chaque story soit directement implémentable. L'exemple du planning Excel actuel sera traité plus tard, dans la story des exports (PRD §10, question 1).

## Requirements Inventory

### Functional Requirements

FR1 : Le Responsable planning peut créer, modifier et supprimer des salles, avec un nom. La suppression d'une salle utilisée dans un planning existant affiche un avertissement et demande une confirmation.
FR2 : Le Responsable planning peut créer, modifier et supprimer des types de cours : nom, durée de session, volume horaire par groupe et horaires fixes (jours de la semaine, heure de début, heure de fin). L'outil signale toute incohérence entre le volume et les horaires sur la durée de session (« 60 h prévues, mais les horaires ne permettent que 57 h »).
FR3 : Le Responsable planning indique le pays de l'établissement. Le système charge les jours fériés officiels de ce pays pour l'année, depuis une source fiable (gouvernementale de préférence), affiche la source et la date de consultation, permet d'ajouter, supprimer ou corriger un jour férié (les corrections priment), signale une source injoignable en laissant la saisie manuelle possible. Aucune séance n'est planifiée un jour férié.
FR4 : Le Responsable planning fixe un seuil de dépassement en pourcentage (0 à 100 %, 0 % par défaut), commun à tous les professeurs.
FR5 : Le Responsable planning peut créer, modifier et archiver des professeurs : nom, niveaux autorisés, niveaux préférés (inclus dans les autorisés), volume horaire prévu. Un professeur archivé n'est plus proposé dans les nouveaux plannings mais reste visible dans les plannings passés.
FR6 : Le Responsable planning définit pour chaque professeur ses créneaux hebdomadaires d'indisponibilité, sur une grille de la semaine ; sans indisponibilité, il est disponible.
FR7 : Le Responsable planning saisit une absence à n'importe quelles dates : un jour (journée entière par défaut, ou plage horaire) ou une période (journées entières par défaut, heure de départ et heure de retour possibles aux bornes), sur la fiche du professeur ou depuis le mois ; aucun type ni motif stocké. Une absence saisie après la génération déclenche le remplacement (FR19) pour les séances concernées.
FR8 : Le Responsable planning crée une session avec un type de cours et une date de début ; la date de fin se déduit de la durée de session. Une session peut reprendre les groupes de la précédente.
FR9 : Le Responsable planning crée, modifie et supprime les groupes d'une session, avec un nom et un niveau.
FR10 : Le système génère les séances de chaque groupe à partir des horaires fixes et du calendrier de la session, en excluant les jours fériés, et liste les séances retirées pour permettre le rattrapage.
FR11 : Le Responsable planning lance la génération d'un mois de planification : toutes les sessions actives du mois sont calculées ensemble, les affectations verrouillées sont conservées, et le résultat est soit un planning complet, soit un diagnostic, jamais un planning partiel présenté comme valide.
FR12 : Tout planning produit respecte les contraintes strictes C-1 à C-8 (pas de chevauchement professeur, indisponibilités et absences, niveaux autorisés, pas de chevauchement salle, un professeur et une salle par séance, plafond de charge avec seuil, allongement ≤ 30 min, même salle pour tout le groupe). Deux séances qui se touchent sans se chevaucher sont autorisées.
FR13 : Parmi les plannings valides, le système retient celui qui satisfait le mieux les préférences P-4, puis P-2, P-3 et P-1 (ordre strict, non réglable) ; sur le jeu de référence, aucun autre planning valide ne le bat.
FR14 : Le système revérifie chaque planning contre C-1 à C-8, indépendamment du calcul, avant affichage et avant tout export ; il affiche le statut de conformité (« 0 violation ») et désigne précisément toute violation.
FR15 : Quand aucun planning valide n'existe, le système affiche un diagnostic en langage clair qui nomme les éléments et contraintes en cause, sous forme d'un ensemble de causes minimal.
FR16 : Pour chaque cause, le système propose au moins une modification qui lèverait le blocage ; rien ne s'applique automatiquement.
FR17 : Pour chaque groupe qui perd des heures à cause d'un jour férié, le Responsable planning choisit le rattrapage en fin de session ou par allongement (30 min au plus par séance) ; le système chiffre les heures manquantes si le rattrapage est incomplet.
FR18 : Les séances ajoutées ou allongées respectent C-1 à C-8, y compris la même salle (C-8).
FR19 : Quand une absence touche des séances déjà affectées, le système propose pour chacune des remplaçants libres, autorisés et dont la charge reste dans le seuil, triés par niveau préféré puis par charge ; sans candidat, il propose les pistes de FR16.
FR20 : Le Responsable planning valide un remplaçant ; aucun remplacement ne s'applique sans sa validation, et les autres affectations restent inchangées.
FR21 : Le Responsable planning modifie le professeur ou la salle d'une séance ; toute modification manuelle devient une affectation verrouillée ; une modification qui violerait une contrainte stricte est refusée avec la contrainte en cause ; une affectation peut être déverrouillée ; on verrouille une séance ou toutes les séances d'un groupe.
FR22 : Le Responsable planning relance la génération en conservant toutes les affectations verrouillées ; si elles rendent le planning impossible, le diagnostic les désigne comme cause possible.
FR23 : Pour chaque professeur, le système affiche les heures affectées, le volume prévu, l'écart en heures et en %, la marge avant le seuil, et un repère sous-emploi / conforme / sur-emploi dans le seuil.
FR24 : Le Responsable planning exporte un planning valide en Excel (.xlsx), en vue générale, par professeur et par salle.
FR25 : Le Responsable planning exporte un planning valide en PDF (A4 paysage), selon les mêmes trois vues.
FR26 : L'export est impossible tant que la vérification signale une violation.
FR27 : Le Responsable planning se connecte avec son compte (identifiant et mot de passe) ; comptes et établissements sont créés par l'exploitant ; pas de rôles en V1.
FR28 : Un compte est rattaché à un ou plusieurs établissements ; le Responsable planning choisit celui dans lequel il travaille et ne voit jamais les données d'un autre.

### NonFunctional Requirements

NFR1 (Exactitude) : zéro violation de C-1 à C-8 dans tout planning affiché ou exporté. C'est l'exigence la plus importante du produit.
NFR2 (Performance génération) : un mois de 15 professeurs et 20 groupes se génère en moins de 2 minutes.
NFR3 (Performance affichage) : l'affichage d'un planning et les exports prennent moins de 5 secondes.
NFR4 (Plateforme) : application web sur ordinateur, navigateurs récents Chrome, Edge et Firefox ; ni tablette ni mobile en V1.
NFR5 (Langue) : interface et exports en français.
NFR6 (Disponibilité) : application en ligne ; une interruption ponctuelle est acceptable, sans astreinte.
NFR7 (Durabilité) : sauvegarde au moins quotidienne ; aucune perte de configuration d'une session à l'autre.
NFR8 (Sécurité transport) : tous les échanges en HTTPS, certificat gratuit renouvelé automatiquement.
NFR9 (Sécurité mots de passe) : jamais stockés en clair, hachage par un algorithme reconnu.
NFR10 (RGPD, minimisation) : seulement les noms des professeurs et leurs absences datées ; ni motif d'absence ni coordonnées.
NFR11 (RGPD, hébergement) : données hébergées dans l'Union européenne, quel que soit le pays de l'Alliance.
NFR12 (Coût) : budget d'hébergement modeste, adapté à quelques établissements sur une même installation.

### Additional Requirements

**Préalables et socle (Epic 1, story 1)**
- **Pas de starter imposé :** le modèle React + Vite + TypeScript existant dans `app/` est remplacé (la démo kanban disparaît) ; le serveur `server/` est créé de zéro selon la structure d'AD-2 et le Structural Seed.
- **Préalable :** créer un dépôt Git dédié à `bmad project` (le dépôt actuel a pour racine `C:\Users\User`), puis la CI GitHub Actions.
- **Stack figée** (versions de la section Stack) : Python 3.14, FastAPI 0.165, SQLAlchemy 2.1, Alembic 1.20, OR-Tools 9.15, XlsxWriter 3.3, WeasyPrint 70, Babel 2.19, import-linter 2.17, uv ; Node 26, React 19.3, Vite 8.4, TypeScript 7.0, Tailwind 4, shadcn/ui, React Router 8, TanStack Query 5 / Table 9 / Virtual 3, openapi-typescript 7.13 / openapi-fetch 0.17.

**Architecture du code**
- AD-1 : la SPA ne fait qu'afficher et saisir ; tout calcul de règle, génération, vérification et export a lieu dans le serveur Python.
- AD-2 : architecture hexagonale ; `domain/` n'importe que la bibliothèque standard ; `ortools` seulement dans `adapters/solver`, `sqlalchemy` dans `adapters/db`, `fastapi` dans `web/` ; contrat import-linter en CI.
- AD-3 : types de la SPA générés depuis l'OpenAPI (`app/src/api/schema.d.ts`, openapi-typescript 7 avec TypeScript 5 isolé) ; appels via openapi-fetch ; la CI échoue si le fichier généré diffère.
- AD-4 : `domain/verifier` est la seule implémentation de C-1..C-8 (tests unitaires par contrainte) ; refus de modification, candidats au remplacement et raisons « grisées » calculés par le serveur ; `domain/workload.assigned_minutes` seule fonction de charge, C-6 en entiers (`assigned × 100 ≤ planned × (100 + pct)`) ; `domain/diagnosis` seul générateur de pistes.
- AD-5 : le statut de conformité n'est jamais stocké : chaque lecture du statut et chaque export relancent le vérificateur ; empreinte unique `domain/fingerprint` (JSON canonique `v1:` + SHA-256) ; chaque run stocke empreinte et `ProblemSnapshot` ; `export_record` pour « Exporté le … · modifié depuis » ; statut du mois calculé par le serveur seul.
- AD-6 : deux tables d'affectation (`lesson_assignment` pour le professeur par séance, `group_room_assignment` pour la salle du groupe), drapeau `locked` ; chemins d'écriture fermés (fin de génération réussie, action manuelle validée qui verrouille, suppression explicite d'entité référencée) ; une absence ne désaffecte jamais ; un seul worker uvicorn ; une seule génération à la fois par établissement (index unique partiel, `GENERATION_EN_COURS`) et une file unique : un seul solveur à la fois sur l'installation, les autres runs `en_attente`.
- AD-7 : solveur dans un processus séparé, sur un `ProblemSnapshot` figé ; cible < 2 min, limite dure 5 min ; états `en_attente`, `en_cours`, `réussie`, `infaisable`, `annulée`, `échouée` ; revérification avant écriture (`SOLVEUR_INCOHERENT`) ; suivi par la SPA toutes les 2 s ; `OPTIMISATION_NON_TERMINEE`, `DELAI_DEPASSE` ; annulation sans effet ; runs `en_cours` passés à `échouée` au redémarrage.
- AD-8 : CP-SAT, C-1..C-8 dures conditionnées par des littéraux d'hypothèse `(code_contrainte, entité)` ; noyau réduit à un ensemble minimal ; scores P-1..P-4 définis une fois dans `domain/preferences` ; optimisation lexicographique P-4 > P-2 > P-3 > P-1 ; optimum prouvé en CI sur le jeu de référence ; verrous fixés avant résolution.
- AD-9 : le serveur renvoie des `{code, params}` ; registre `domain/codes.py` ; catalogue unique `i18n/fr.json` partagé SPA/exports ; suffixes de paramètres `_date`, `_minute`, `_minutes`, `_pct` ; test CI de couverture du catalogue.
- AD-10 : heure locale de l'établissement sans fuseau ; dates ISO ; heures et durées en minutes entières ; jours ISO (1 = lundi).
- AD-11 : séances calculées (fonction pure de `domain/lessons`), clé `(group_id, date, start_minute)` ; rattrapages déterminés avant résolution, l'allongement ne change que l'heure de fin ; modifier les horaires d'une session planifiée supprime ses affectations après confirmation ; avertissements non bloquants ; affectation orpheline = violation `SEANCE_INEXISTANTE`.
- AD-12 : un adaptateur `HolidaySource` par source (calendrier.api.gouv.fr par zone pour la France, CSV du Cabinet Office pour le Japon, python-holidays ailleurs et en repli ; dates lunaires « à confirmer ») ; chargement une fois par (établissement, pays, année) dans `holiday_load` ; corrections propres à l'établissement, stockées à part et prioritaires (`effective(année)`) ; création de mois refusée si l'année n'est pas chargée (`JOURS_FERIES_NON_CHARGES`) sauf saisie manuelle confirmée ; aucun appel réseau pendant la génération.
- AD-13 : projection unique `PlanningView` pour le tableau et `ExportView` ; rendu XlsxWriter et WeasyPrint (A4 paysage) ; nom et logo de l'établissement et mention de vérification sur chaque export ; police Inter intégrée aux PDF (Aptos jamais servie).
- AD-14 : SQLite unique (WAL, clés étrangères), logo inclus (PNG/SVG ≤ 1 Mo, SVG converti en PNG) ; migrations Alembic seules, sauvegarde avant migration ; sauvegarde quotidienne chiffrée vers un S3 en UE, rétention 30 jours, script `deploy/restore` testé en CI ; professeurs archivés et anonymisables (RGPD).
- AD-15 : `deploy/compose.yaml` avec `caddy` (HTTPS Let's Encrypt, `EDT_DOMAIN`), `server` (FastAPI 1 worker, SPA sur `/`, API sur `/api`), `backup` ; volume nommé pour SQLite ; configuration par variables `EDT_*` ; image `python:3.14-slim` multi-arch (arm64, amd64) publiée sur GHCR ; mise à jour par `docker compose pull && up -d` ; proxy Vite en dev, jamais de CORS ; cible Oracle Cloud Always Free UE.
- AD-16 : comptes créés par l'exploitant avec la CLI (`edt create-account` en Argon2id, `edt create-establishment`, `edt grant`, `edt revoke`), sans rôles en V1 ; session en base (cookie `HttpOnly; Secure; SameSite=Strict`, expiration glissante) ; tentatives de connexion limitées ; toutes les routes `/api/*` protégées sauf `/api/auth/login` ; `401 SESSION_EXPIREE` ; retour après connexion limité aux chemins internes ; réinitialisation par `edt create-account --reset`.
- AD-17 : données serveur via TanStack Query uniquement ; filtres, tri et onglet ouvert dans l'URL ; « Annuler » d'un Toast = restauration serveur de l'état précédent exact, verrou compris.
- AD-19 : isolation des établissements dans une base partagée : `establishment_id` non nul sur toute table métier (test sur les métadonnées), appartenance `account_establishment`, routes métier sous `/api/establishments/{id}/…` avec `404 ETABLISSEMENT_INTROUVABLE` hors appartenance, dépôts toujours filtrés, test d'isolation par ressource, établissement actif dans l'URL de la SPA (`/e/{id}/…`), `establishment_id` dans les journaux.
- AD-18 : chaque mois est autonome : à la création, copie des professeurs du mois (présence, niveaux, volume, indisponibilités récurrentes), du seuil, des jours fériés effectifs et des horaires des types de cours de chaque session ; vérificateur, solveur, charge et empreinte ne lisent que ces tables ; l'établissement ne touche jamais un mois existant ; absences non copiées (faits datés rattachés au professeur, lus par le mois pour ses dates) ; archivés non copiés ; sessions et rattrapages bornés au mois (`SESSION_HORS_MOIS`) ; reprise du mois précédent = groupes seulement.

**Conventions transverses**
- Code en anglais selon le glossaire FR → code ; textes utilisateur via le catalogue seulement.
- API REST `/api/<ressources>` en `snake_case`, actions métier en sous-ressources (`/generate`, `/cancel`, `/exports`) ; erreurs `{code, params, details}` avec 422 (règle), 409 (conflit), 401 (session).
- Journaux JSON sur stdout, sans nom de professeur.
- Tests : pytest, tests par contrainte, jeu de référence (15 professeurs, 20 groupes) pour la génération < 2 min avec optimum prouvé et l'affichage/export < 5 s ; SPA : oxlint et `tsc` ; CI : import-linter, dérive du contrat, registre des codes, restauration.

**Différé, à trancher dans la story concernée**
- Bande « conforme » de FR23 (égalité stricte ou tolérance) — story de la charge.
- Formules exactes de P-1..P-4 et algorithme de répartition des allongements — stories FR13 et FR17.
- Mise en page détaillée des exports — story des exports, avec l'exemple Excel de Julien.

### UX Design Requirements

**Fondations visuelles (DESIGN.md)**
UX-DR1 : Implémenter les jetons de couleur en surcouche de shadcn : `primary` #0F766E, `destructive` #DC2626, couleurs et surfaces d'état (`status-ok`, `status-warning`, `status-info`, `status-violation` et leurs `*-surface`), `locked`/`locked-surface`, `row-hover`, `row-selected`, `row-selected-marker`, `active-cell-ring`, `availability-cell-border` ; thème clair seulement ; contraste ≥ 4,5:1 pour chaque couple texte/fond d'état et ≥ 3:1 pour les éléments interactifs.
UX-DR2 : Implémenter la typographie : Aptos Display pour `page-title` (22 px/600) et `section-title` (16 px/600), Aptos pour `body` (14 px), `table` (13 px), `numeric` (13 px/500) et `label` (12 px/500), pile de repli `'Segoe UI', system-ui, sans-serif` ; chiffres tabulaires pour toutes les heures et tous les volumes ; Aptos n'est jamais servie comme police web (AD-13).
UX-DR3 : Implémenter les rayons (`sm` 4 px, `md` 6 px, `lg` 8 px, `full`) et les espacements nommés (`table-row` 36 px, `table-row-compact` 28 px, `sidebar` 232 px, `side-panel` 400 px, `page-gutter` 24 px) ; ombres réservées aux éléments flottants.
UX-DR4 : Règle « une couleur ne porte jamais seule une information » : chaque état combine couleur, icône et libellé.

**Mise en page et navigation (EXPERIENCE.md)**
UX-DR5 : Coquille d'application : barre latérale fixe avec la marque d'établissement (logo facultatif ≤ 32 px + nom) et deux entrées seulement, « Mois de planification » et « Établissement » ; contenu pleine largeur ; cible ≥ 1280 px.
UX-DR6 : Page Établissement en cinq onglets (Réglages · Types de cours · Salles · Professeurs · Jours fériés), onglet ouvert conservé dans l'URL.
UX-DR7 : Page d'un mois en quatre onglets (Groupes · Professeurs du mois · Fériés et rattrapages · Planning), l'onglet Diagnostic remplaçant Planning si la génération est infaisable ; en-tête avec le statut du mois et le bouton « Générer le planning » visible depuis tous les onglets ; « Groupes » ouvert par défaut tant que le mois n'est pas généré, « Planning » ensuite.
UX-DR8 : Barre d'onglets avec état : icône d'état (à faire, terminé, attention, bloquant) et résumé sous le libellé (« 2 sessions · 9 groupes »), en texte accessible ; ordre de remplissage libre ; conditions bloquantes : aucune session, session sans groupe, groupe touché par un férié sans mode de rattrapage.
UX-DR9 : Statuts d'un mois en pilules `month-status-*` : En préparation, Calcul en cours, Généré · conforme, À revoir, Infaisable ; mention texte « Exporté le … » et « Exporté le … · modifié depuis ».
UX-DR10 : Règles d'empilement : au plus un `Sheet` à la fois, contenu remplacé avec « Retour » pour une navigation interne, seul un `AlertDialog` au-dessus d'un `Sheet` ; panneaux latéraux non modaux (charge, remplacement) à côté du tableau ; le `Sheet` modal est réservé à la grille des indisponibilités, à la liste des absences et aux pistes du diagnostic.

**Composants de configuration**
UX-DR11 : Tableaux de configuration modifiables comme dans Excel (types de cours, salles, professeurs, groupes, professeurs du mois) : `Tab` cellule suivante, `Entrée` valide et ouvre une nouvelle ligne, `Échap` annule ; enregistrement à la validation ou en quittant la ligne, marque « ✓ Enregistré » et Toast « Annuler » 10 s ; ligne invalide gardée en édition avec l'erreur sous la cellule.
UX-DR12 : Tableau des types de cours : nom, jours (six cases lundi–samedi), début, fin, durée de session, volume par groupe, colonne Cohérence en direct (forme compacte « 60 h prévues, horaires : 57 h »), non bloquante.
UX-DR13 : Tableau des professeurs (Établissement) : nom, sélecteur de niveaux, volume habituel par mois, résumé des indisponibilités récurrentes (« Toujours disponible » par défaut) avec bouton « Indisponibilités », résumé des absences avec bouton « Absences » (`Sheet` de la liste) ; archivage via le menu de ligne ; case « Afficher les archivés ».
UX-DR14 : Sélecteur de niveaux : six pastilles A1–C2 à trois états cycliques au clic (non autorisé en pointillés, autorisé en contour sarcelle, préféré en fond plein avec étoile) ; préférés toujours inclus dans les autorisés ; clavier flèches + `Espace`.
UX-DR15 : Grille des indisponibilités récurrentes dans un `Sheet` (cellule cochée = indisponible) : lundi–samedi, 7 h–22 h, pas de 30 min ; glisser pour cocher/décocher selon la première cellule, clic unitaire ; horaires des types de cours en hachures comme repères ; raccourcis « Copier le lundi sur toute la semaine » et « Tout effacer » ; depuis le mois, case « Enregistrer aussi comme indisponibilités habituelles » (décochée) ; enregistrement explicite, avertissement à la fermeture sans enregistrer ; clavier complet (flèches, `Espace`, `Maj`+flèches), annonce « Mardi 9 h–9 h 30, indisponible ».
UX-DR16 : Réglages de l'établissement : nom, pays (pilote les jours fériés, indépendant de la langue), zone pour la France, logo (PNG/SVG ≤ 1 Mo), seuil de dépassement ; enregistrement explicite.
UX-DR17 : Liste des jours fériés : sélecteur d'année, origine de chaque date (« Source officielle », « Ajouté à la main », « Corrigé »), source et date de consultation affichées, « Recharger depuis la source » qui conserve les corrections, bandeau Attention si la source est injoignable.
UX-DR18 : Dialogue Créer un mois : choix du mois (mois existants grisés « Déjà créé »), une case par type de cours avec date de début (par défaut le premier jour prévu), date de fin en lecture seule, option « Reprendre les groupes du mois précédent » cochée par défaut ; copie systématique des valeurs habituelles.
UX-DR19 : Liste des groupes par session : nom et niveau modifiables ; boutons d'ajout rapide « + A1 »… « + C2 » ; nom proposé automatiquement (niveau.numéro d'ordre dans le mois : A1.1, A1.2…), modifiable et unique dans le mois ; suppression d'un groupe planifié par `AlertDialog` avec le nombre de séances.
UX-DR20 : Tableau Professeurs du mois : interrupteur « Ce mois-ci », volume du mois, indisponibilités du mois (résumé + grille), heures disponibles calculées sur les créneaux de cours du mois (indisponibilités, fériés et absences déduits), absences (puces + « + Absence ») ; marque « modifié pour ce mois » avec « Habituel : 32 h · Reprendre l'habituel » ; ligne en Attention si heures disponibles < volume.
UX-DR21 : Saisie d'absence (même formulaire dans le `Sheet` Absences et en `Popover` sur la ligne du mois) : « Un jour » ou « Une période », journée entière par défaut, heures demandées aux bornes si décochée (« Part à », « Revient à »), dates non limitées au mois, aucun champ motif ; si le mois est généré et des séances affectées sont touchées, bandeau « N séances touchées. Proposer des remplaçants. » qui ouvre Planning avec le panneau Remplacement.
UX-DR22 : Onglet Fériés et rattrapages : par groupe touché, séances retirées, heures perdues, choix segmenté « En fin de session / Par allongement », résultat en direct (« Rattrapé en totalité » / « 1 h 30 manquante ») ; bouton « Appliquer à tous les groupes touchés » ; aucun choix par défaut ; un nouveau groupe touché remet l'onglet « à faire ».

**Composants du planning**
UX-DR23 : Tableau de planning : une ligne par séance (date, jour, horaire, type de cours, groupe, niveau, professeur, salle), tri par colonne (défaut : date, heure, groupe), filtres (professeur, salle, groupe, type de cours, semaine, violations seulement) conservés dans l'URL, trois vues prédéfinies Générale / Par professeur (sous-totaux) / Par salle, en-tête collant, défilement virtualisé (400 à 800 lignes), pas de défilement horizontal à 1280 px ; ligne sélectionnée avec liseré, cellule active avec contour 2 px ; navigation clavier (flèches, `Entrée`, `Échap`, `/` pour la barre de filtres) ; ligne en violation marquée.
UX-DR24 : Cellules Professeur et Salle : `Combobox` avec les choix valides en tête (tri des remplaçants), choix invalides grisés avec la raison renvoyée par le serveur (`option-disabled`) ; portée professeur « cette séance » ou « tout le groupe » ; portée salle toujours le groupe (C-8) ; le choix verrouille le champ concerné ; Toast « Annuler » 10 s.
UX-DR25 : Indicateur de verrou par champ (cadenas `locked` dans la cellule) : déverrouiller la séance, le groupe ou la salle du groupe ; compteur « N professeurs verrouillés · N salles verrouillées » avec filtre.
UX-DR26 : Bandeau de conformité : variantes OK (« 0 violation · vérifié à HH h MM »), Violation (nombre + « Voir les violations » qui active le filtre), Attention (données modifiées depuis la génération, 0 violation, export possible) ; reflète toujours la dernière vérification automatique.
UX-DR27 : Bouton Générer : désactivé avec la raison et le lien vers l'onglet à compléter ; confirmation « Les affectations non verrouillées seront recalculées. {professeurs} professeurs et {salles} salles verrouillés seront conservés. » si un planning existe.
UX-DR28 : Carte de calcul : remplace le tableau pendant la génération, indicateur indéterminé, temps écoulé, rappel « Jusqu'à 2 minutes », bouton « Annuler » ; calcul poursuivi si on quitte la page, statut « Calcul en cours » dans la liste, Toast de résultat sur n'importe quelle page ; états d'échec (« Le calcul n'a pas pu aboutir. Réessayer. »).
UX-DR29 : Panneau de charge non modal : par professeur, heures affectées, volume prévu, écart h et %, marge avant seuil, badge Sous-emploi / Conforme / Sur-emploi (icône + libellé) ; clic = filtre du tableau ; ouvert par défaut ≥ 1440 px, fermé entre 1280 et 1439 px.
UX-DR30 : Panneau Remplacement non modal : une section par séance touchée, candidats triés avec charge avant/après, « Appliquer le même remplaçant à toutes », « Valider les remplacements » sans confirmation supplémentaire (Toast « Annuler ») ; sans candidat, message et pistes FR16.
UX-DR31 : Carte de diagnostic : une carte par cause minimale, éléments en cause en liens, pistes en boutons secondaires ouvrant un `Sheet` positionné sur le bon champ (choix intermédiaire puis remplacement du contenu avec « Retour ») ; après modification, « Modification faite. Relancer la génération. » ; verrous en cause → « Déverrouiller » ; lien « Voir le dernier planning conforme » en lecture seule.
UX-DR32 : Dialogue Export : format (Excel/PDF), vues multiples, sélection des professeurs pour la vue Par professeur, « Préparation du fichier… », échec avec « Réessayer » ; export bloqué avec explication et lien si violation ; nom de fichier `planning-{etablissement}-{AAAA-MM}-{vue}.{xlsx|pdf}` ; plusieurs vues = un fichier Excel à onglets ou un PDF unique ; exports avec nom, logo, mois, vue et « Vérifié : 0 violation · {date} ».

**États, voix et accessibilité**
UX-DR33 : États transverses : chargement (`Skeleton`), premier lancement (Établissement sur Réglages, « Créer un mois » désactivé tant qu'il n'existe pas au moins une salle, un type de cours et un professeur), onglet vide, aucun mois, aucun résultat de filtre, erreur réseau (« Enregistrement impossible. Réessayer. », saisie conservée), session expirée (retour à la page d'origine), identifiants incorrects, professeur archivé « (archivé) ».
UX-DR34 : Voix : phrases courtes, impersonnelles, vocabulaire du glossaire ; codes C-1..C-8 jamais seuls ; messages paramétrés traduisibles ; exemples de Voice and Tone repris dans le catalogue.
UX-DR35 : Internationalisation : toutes les chaînes par clés de traduction, mise en forme `Intl` selon la locale (« mardi 2 mars », « 9 h–12 h », semaine au lundi, 24 h), libellés extensibles de 30 % sans largeur fixe.
UX-DR36 : Accessibilité WCAG 2.2 AA : vrais tableaux avec `aria-sort` et annonce du nombre de lignes, zones `aria-live` (polite pour le calcul, assertive pour violations et échecs), états lus en texte, ordre de tabulation = ordre de lecture, `Échap` ferme l'élément du dessus et rend le focus, lisible à 200 % de zoom.
UX-DR37 : Formulaire de connexion : identifiant, mot de passe, « Se connecter » ; message unique « Identifiant ou mot de passe incorrect » ; mot de passe vidé, identifiant conservé.

### FR Coverage Map

FR1 : Epic 2 - Salles
FR2 : Epic 2 - Types de cours, horaires et cohérence
FR3 : Epic 2 - Jours fériés (source, corrections)
FR4 : Epic 2 - Seuil de dépassement
FR5 : Epic 2 - Professeurs (niveaux, volume, archivage)
FR6 : Epic 2 - Indisponibilités récurrentes (grille)
FR7 : Epic 2 (saisie sur la fiche du professeur), Epic 3 (affichage et ajout dans le mois) et Epic 7 (remplacement déclenché)
FR8 : Epic 3 - Création du mois et de ses sessions
FR9 : Epic 3 - Groupes
FR10 : Epic 3 - Séances déduites et séances retirées
FR11 : Epic 4 - Lancer la génération
FR12 : Epic 4 - Contraintes strictes C-1 à C-8
FR13 : Epic 4 - Préférences P-4, P-2, P-3, P-1
FR14 : Epic 4 - Vérification indépendante et statut de conformité
FR15 : Epic 6 - Diagnostic minimal
FR16 : Epic 6 - Pistes de solution
FR17 : Epic 3 - Choix et chiffrage du rattrapage
FR18 : Epic 4 - Séances rattrapées planifiées dans les contraintes
FR19 : Epic 7 - Candidats au remplacement
FR20 : Epic 7 - Validation du remplacement
FR21 : Epic 7 - Modification manuelle et verrouillage
FR22 : Epic 7 - Recalcul autour des verrous (Epic 6 pour les verrous en cause dans le diagnostic)
FR23 : Epic 4 - Charge des professeurs
FR24 : Epic 5 - Export Excel
FR25 : Epic 5 - Export PDF
FR26 : Epic 5 - Blocage de l'export non conforme
FR27 : Epic 1 - Connexion
FR28 : Epic 1 - Choix de l'établissement et isolation

## Epic List

### Epic 1 : Accéder à l'application en ligne
Le Responsable planning se connecte à son compte sur une adresse HTTPS, choisit l'établissement dans lequel il travaille et retrouve la coquille de l'application (barre latérale, deux entrées) ; ses données sont sauvegardées chaque jour dans l'UE. Le socle technique (dépôt Git dédié, CI, structure hexagonale, contrat d'API généré, catalogue de textes, jetons visuels) est posé au fil des stories qui livrent cet accès.
**FRs covered:** FR27, FR28 · NFR4 à NFR9, NFR11, NFR12 · AD-1 à AD-3, AD-9, AD-10, AD-14 à AD-17, AD-19 · UX-DR1 à UX-DR5, UX-DR10, UX-DR33 à UX-DR37 (fondations)

### Epic 2 : Décrire l'établissement
Le Responsable planning décrit une fois pour toutes, dans les cinq onglets de la page Établissement, les réglages, les types de cours et leurs horaires, les salles, les professeurs (niveaux, volume, indisponibilités récurrentes et absences) et les jours fériés chargés depuis la source officielle.
**FRs covered:** FR1, FR2, FR3, FR4, FR5, FR6, FR7 (saisie) · AD-12, AD-14 · UX-DR6, UX-DR11 à UX-DR17

### Epic 3 : Préparer un mois
Le Responsable planning crée un mois, reprend les groupes du mois précédent, ajoute des groupes nommés automatiquement, ajuste les professeurs du mois et leurs absences, voit les séances retirées par un férié et choisit le rattrapage.
**FRs covered:** FR7 (saisie), FR8, FR9, FR10, FR17 · AD-11, AD-18 · UX-DR7, UX-DR8, UX-DR9, UX-DR18 à UX-DR22

### Epic 4 : Générer un planning conforme
Le Responsable planning lance la génération, suit ou annule le calcul, obtient un planning complet à « 0 violation » qu'il consulte et filtre dans le tableau, et voit la charge de chaque professeur.
**FRs covered:** FR11, FR12, FR13, FR14, FR18, FR23 · NFR1, NFR2, NFR3 · AD-4 à AD-8, AD-13 · UX-DR23, UX-DR26 à UX-DR29

### Epic 5 : Exporter et diffuser
Le Responsable planning exporte le planning vérifié en Excel et en PDF (générale, par professeur, par salle) ; l'export est impossible en cas de violation. Le parcours UJ-1 est complet.
**FRs covered:** FR24, FR25, FR26 · AD-5, AD-13 · UX-DR32

### Epic 6 : Comprendre et lever un blocage
Quand aucun planning n'est possible, le Responsable planning lit un diagnostic minimal en langage clair, suit une piste qui l'amène au bon champ, puis relance la génération (UJ-2).
**FRs covered:** FR15, FR16, FR22 (verrous en cause) · AD-8 · UX-DR31

### Epic 7 : Ajuster à la main et remplacer
Le Responsable planning modifie un professeur ou une salle avec refus expliqué, verrouille et déverrouille, relance autour des verrous, et remplace un professeur absent en validant le remplaçant (UJ-3).
**FRs covered:** FR7 (remplacement déclenché), FR19, FR20, FR21, FR22 · AD-6, AD-17 · UX-DR24, UX-DR25, UX-DR30


### Epic 8 : Commercialiser
L'exploitant ouvre le produit à d'autres Alliances en toute sécurité : rôles et gestion des membres, double authentification, mot de passe oublié par courriel, journal d'audit des connexions, export et effacement des données d'un établissement. Après la V1.
**FRs covered:** PRD §8.2 (fonctions de commercialisation) · AD-14, AD-16, AD-19
## Epic 1 : Accéder à l'application en ligne

Le Responsable planning se connecte à son compte sur une adresse HTTPS, choisit l'établissement dans lequel il travaille et retrouve la coquille de l'application ; ses données sont sauvegardées chaque jour dans l'UE. Le socle technique est posé par les stories qui livrent cet accès.

### Story 1.1 : Initialiser le dépôt, le squelette et la CI

En tant que développeur du projet,
je veux un dépôt Git dédié avec le squelette SPA + serveur et une CI qui fait respecter les règles d'architecture,
afin que chaque story suivante parte d'une base saine et contrôlée automatiquement.

**Acceptance Criteria:**

**Étant donné** le dossier `bmad project`, aujourd'hui inclus dans un dépôt dont la racine est `C:\Users\User`
**Quand** le dépôt dédié est créé
**Alors** `bmad project` est la racine d'un nouveau dépôt Git, avec un `.gitignore` qui exclut `.env`, les bases SQLite, `node_modules` et les artefacts de build
**Et** l'ancien dépôt parent n'est pas modifié

**Étant donné** le Structural Seed de l'architecture
**Quand** le squelette est créé
**Alors** `app/` contient une SPA React 19.3 + Vite 8.4 + TypeScript 7.0 + Tailwind 4 qui remplace la démo kanban, et `server/` contient le paquet `edt` avec `domain/`, `application/`, `adapters/`, `web/` et `config.py` (FastAPI 0.165, Python 3.14, uv)
**Et** `GET /api/health` répond `200`, et la SPA s'affiche en dev, le proxy Vite redirigeant `/api` vers uvicorn sans CORS (AD-15)

**Étant donné** la CI GitHub Actions
**Quand** une branche est poussée
**Alors** la CI exécute pytest, import-linter (AD-2 : `domain/` sans import hors bibliothèque standard), oxlint et `tsc`
**Et** elle échoue si `app/src/api/schema.d.ts`, régénéré par openapi-typescript 7 avec TypeScript 5 isolé, diffère de la version commitée (AD-3)

**Étant donné** le registre `domain/codes.py` et le catalogue `i18n/fr.json` (AD-9)
**Quand** la CI tourne
**Alors** un test échoue si un code du registre n'a pas de clé dans le catalogue

### Story 1.2 : Se connecter avec le compte unique

En tant que Responsable planning,
je veux me connecter avec mon identifiant et mon mot de passe,
afin que personne d'autre n'accède aux données de l'établissement (FR27).

**Acceptance Criteria:**

**Étant donné** un serveur sans compte
**Quand** l'exploitant lance `edt create-account`
**Alors** un compte unique est créé avec un mot de passe haché en Argon2id (NFR9), et `edt create-account --reset` permet de le réinitialiser

**Étant donné** l'écran de connexion (UX-DR37)
**Quand** je saisis un identifiant et un mot de passe corrects
**Alors** une session est créée en base (table `auth_session`), posée dans un cookie `HttpOnly; Secure; SameSite=Strict`, et j'arrive sur la page demandée (chemin interne uniquement)

**Étant donné** des identifiants incorrects
**Quand** je valide
**Alors** le message unique « Identifiant ou mot de passe incorrect » s'affiche, le mot de passe est vidé et l'identifiant conservé
**Et** les tentatives répétées sont limitées par le serveur

**Étant donné** une session expirée
**Quand** j'appelle n'importe quelle route `/api/*` autre que `/api/auth/login`
**Alors** le serveur répond `401` avec le code `SESSION_EXPIREE`, et la SPA renvoie vers la connexion puis me ramène à la page d'origine
**Et** un test vérifie qu'aucune route `/api/*` n'est accessible sans session (dépendance posée au routeur racine, AD-16)

### Story 1.3 : Coquille de l'application et fondations visuelles

En tant que Responsable planning,
je veux retrouver après connexion une application claire avec ses deux entrées,
afin de savoir d'emblée où configurer l'établissement et où planifier les mois.

**Acceptance Criteria:**

**Étant donné** que je suis connecté
**Quand** l'application s'affiche
**Alors** une barre latérale fixe de 232 px montre la marque d'établissement (le nom seul tant qu'aucun logo n'est réglé) et deux entrées : « Mois de planification » et « Établissement » (UX-DR5)
**Et** chaque entrée mène à une page vide avec un état vide rédigé (UX-DR33)

**Étant donné** les jetons de DESIGN.md
**Quand** la SPA est construite
**Alors** les couleurs (dont `primary` #0F766E, les couleurs d'état et leurs surfaces, `locked` et les marqueurs de sélection), la typographie (Aptos Display / Aptos avec repli Segoe UI, chiffres tabulaires), les rayons et les espacements nommés sont déclarés comme jetons Tailwind/shadcn (UX-DR1 à UX-DR3)
**Et** l'application ne sert aucune police Aptos (AD-13)
**Et** chaque état visuel combine couleur, icône et libellé, jamais la couleur seule (UX-DR4)

**Étant donné** les composants shadcn de base (`Button`, `Tabs`, `Sheet`, `Dialog`, `AlertDialog`, `Toast`, `Skeleton`, `Combobox`, `Popover`, `Table`, `Tooltip`, `Badge`)
**Quand** ils sont installés dans `app/src/components/ui`
**Alors** un Toast « Annuler » de 10 s et un `Skeleton` de chargement sont disponibles pour les stories suivantes
**Et** la règle d'empilement (un seul `Sheet`, seul un `AlertDialog` autorisé au-dessus) est appliquée par le code partagé (UX-DR10)

**Étant donné** une erreur réseau ou serveur lors d'un enregistrement
**Quand** elle survient
**Alors** le Toast « Enregistrement impossible. Réessayer. » s'affiche et la saisie est conservée (UX-DR33)
**Et** tous les textes viennent de `i18n/fr.json`, et toutes les dates et heures passent par `Intl` (UX-DR34, UX-DR35)

**Étant donné** la coquille
**Quand** on la teste au clavier et au lecteur d'écran
**Alors** l'ordre de tabulation suit l'ordre de lecture, `Échap` ferme l'élément du dessus et rend le focus, et la page reste lisible à 200 % de zoom (UX-DR36)

### Story 1.4 : Mettre l'application en ligne en HTTPS

En tant que Responsable planning,
je veux ouvrir l'application à une adresse HTTPS depuis n'importe quel ordinateur,
afin de travailler sans rien installer.

**Acceptance Criteria:**

**Étant donné** la CI
**Quand** une version est étiquetée
**Alors** une image `python:3.14-slim` multi-arch (`linux/arm64`, `linux/amd64`), qui contient le serveur et la SPA compilée, est publiée sur GHCR avec le tag de la version (AD-15)

**Étant donné** `deploy/compose.yaml` avec les services `caddy` et `server`
**Quand** on lance `docker compose up -d` sur un serveur Linux de l'UE avec un `.env` (`EDT_DOMAIN` et les autres `EDT_*`)
**Alors** Caddy obtient et renouvelle automatiquement un certificat Let's Encrypt, sert la SPA sur `/` et l'API sur `/api` (NFR8, NFR11)
**Et** le serveur tourne avec un seul worker uvicorn, et le fichier SQLite vit sur un volume nommé

**Étant donné** une nouvelle version publiée
**Quand** on lance `docker compose pull && docker compose up -d`
**Alors** l'application est mise à jour, et les migrations Alembic s'exécutent au démarrage après une sauvegarde automatique de la base (AD-14)
**Et** une procédure documentée permet de revenir au tag précédent

**Étant donné** la journalisation
**Quand** le serveur traite des requêtes
**Alors** il écrit des lignes JSON sur stdout, sans aucun nom de professeur (RGPD)

### Story 1.5 : Sauvegarder chaque jour et savoir restaurer

En tant que Responsable planning,
je veux que mes données soient sauvegardées chaque jour hors du serveur, dans l'UE,
afin de ne jamais perdre la configuration de mon établissement (NFR7).

**Acceptance Criteria:**

**Étant donné** le service `backup` de `deploy/compose.yaml`
**Quand** la tâche quotidienne s'exécute
**Alors** une copie cohérente de la base (API `backup` de SQLite) est chiffrée, puis envoyée vers un stockage objet compatible S3 situé dans l'UE et configuré par les variables `EDT_BACKUP_*` (AD-14, NFR11)
**Et** les copies de plus de 30 jours sont supprimées

**Étant donné** une sauvegarde existante
**Quand** l'exploitant lance `deploy/restore`
**Alors** la base est restaurée à l'identique, et l'application redémarre dessus
**Et** la CI exécute un test de restauration de bout en bout et échoue s'il ne passe pas

**Étant donné** un échec d'envoi de la sauvegarde
**Quand** il survient
**Alors** il est journalisé en JSON sur stdout, avec un code explicite

### Story 1.6 : Accéder à un ou plusieurs établissements

En tant que Responsable planning,
je veux travailler dans l'établissement (ou les établissements) auquel mon compte est rattaché,
afin que chaque Alliance ne voie que ses propres données (FR28, AD-19).

**Acceptance Criteria:**

**Étant donné** l'exploitant
**Quand** il lance `edt create-establishment "Alliance de Lyon"` puis `edt grant <compte> <établissement>`
**Alors** l'établissement existe (nom seul, tables `establishment` et `account_establishment`) et le compte y a accès ; `edt revoke` retire l'accès

**Étant donné** un compte rattaché à un seul établissement
**Quand** il se connecte
**Alors** il arrive dans cet établissement (`/e/{id}/mois`) sans rien choisir, et la marque de la barre latérale affiche son nom

**Étant donné** un compte rattaché à plusieurs établissements
**Quand** il se connecte
**Alors** il arrive dans le dernier utilisé (mémorisé dans le navigateur), ou choisit dans une liste la première fois
**Et** la marque de la barre latérale ouvre un menu pour changer d'établissement

**Étant donné** un compte rattaché à aucun établissement
**Quand** il se connecte
**Alors** une page lui indique qu'aucun établissement ne lui est encore ouvert, avec « Se déconnecter »

**Étant donné** un compte A et un établissement B auquel il n'est pas rattaché
**Quand** A appelle une route `/api/establishments/{B}/…`
**Alors** le serveur répond `404 ETABLISSEMENT_INTROUVABLE`
**Et** un test échoue si une table métier n'a pas de colonne `establishment_id` (AD-19)

## Epic 2 : Décrire l'établissement

Le Responsable planning décrit une fois pour toutes, dans les cinq onglets de la page Établissement, le cadre stable de son établissement. Ces valeurs sont les valeurs habituelles que chaque mois recopiera (AD-18).

### Story 2.1 : Régler l'établissement

En tant que Responsable planning,
je veux saisir le nom, le pays, le logo et le seuil de dépassement de mon établissement,
afin que l'application, les jours fériés et les exports correspondent à mon Alliance.

**Acceptance Criteria:**

**Étant donné** la page Établissement
**Quand** je l'ouvre
**Alors** elle présente cinq onglets, Réglages · Types de cours · Salles · Professeurs · Jours fériés, et l'onglet ouvert est conservé dans l'URL (UX-DR6, AD-17)
**Et** chaque onglet affiche son icône d'état et son résumé (UX-DR8) ; les onglets dont le contenu n'existe pas encore sont « à faire »

**Étant donné** l'onglet Réglages
**Quand** je saisis le nom, le pays, la zone (pour la France), le seuil de dépassement et j'enregistre avec le bouton « Enregistrer » (UX-DR16)
**Alors** les valeurs sont enregistrées sur l'établissement actif (créé en 1.6, avec son nom), et le nom modifié apparaît dans la marque de la barre latérale
**Et** un autre établissement n'est jamais touché (AD-19)
**Et** le seuil est un pourcentage entier entre 0 et 100, à 0 par défaut ; une valeur hors bornes est refusée avec un code (FR4, AD-4)

**Étant donné** un logo PNG ou SVG de 1 Mo au plus
**Quand** je l'envoie
**Alors** il est stocké dans la base (un SVG est converti en PNG) et s'affiche dans la barre latérale à 32 px de haut au plus (AD-14)
**Et** un fichier trop lourd ou d'un autre format est refusé avec un message clair

**Étant donné** un établissement dont le pays n'est pas encore réglé (UX-DR33)
**Quand** j'y entre
**Alors** la page Établissement s'ouvre d'elle-même sur l'onglet Réglages

### Story 2.2 : Gérer les salles

En tant que Responsable planning,
je veux saisir mes salles à la suite, comme dans un tableur,
afin de les déclarer en quelques secondes.

**Acceptance Criteria:**

**Étant donné** l'onglet Salles sans salle
**Quand** je l'ouvre
**Alors** le tableau affiche « Aucune salle. Ajouter une salle. » (UX-DR33)

**Étant donné** le tableau des salles (UX-DR11)
**Quand** je tape un nom puis `Entrée`
**Alors** la ligne s'enregistre (table `room`), affiche « ✓ Enregistré », et une nouvelle ligne vide s'ouvre en édition
**Et** `Tab` passe à la cellule suivante, `Échap` annule la ligne, et quitter la ligne l'enregistre

**Étant donné** une ligne enregistrée
**Quand** le Toast « Annuler » est utilisé dans les 10 s
**Alors** le serveur restaure l'état précédent exact (AD-17)

**Étant donné** un nom vide ou déjà utilisé
**Quand** je valide la ligne
**Alors** la ligne reste en édition avec l'erreur sous la cellule

**Étant donné** une salle
**Quand** je la supprime
**Alors** un `AlertDialog` demande confirmation avant la suppression (FR1)
**Et** l'avertissement d'une salle utilisée dans un planning existant est ajouté par la story 4.5, quand les affectations de salle existent

### Story 2.3 : Gérer les types de cours et leurs horaires

En tant que Responsable planning,
je veux décrire chaque type de cours avec ses horaires fixes sur une seule ligne,
afin que l'outil sache quand se déroulent les séances.

**Acceptance Criteria:**

**Étant donné** l'onglet Types de cours (UX-DR12)
**Quand** je saisis une ligne
**Alors** elle comporte le nom, les jours (six cases du lundi au samedi), l'heure de début, l'heure de fin, la durée de session et le volume par groupe, stockés dans `course_type` en minutes entières et jours ISO (AD-10)
**Et** le tableau suit le comportement des tableaux de configuration (UX-DR11)

**Étant donné** un type « Intensif matin », du lundi au vendredi de 9 h à 12 h, sur 4 semaines avec 60 h prévues
**Quand** les horaires couvrent exactement 60 h
**Alors** la colonne Cohérence affiche « ✓ 60 h possibles »

**Étant donné** des horaires qui ne permettent que 57 h pour 60 h prévues
**Quand** la ligne est modifiée
**Alors** la colonne Cohérence affiche en direct « 60 h prévues, horaires : 57 h », sous la forme d'un avertissement `{code, params}` non bloquant ; l'enregistrement reste possible (FR2, AD-11)

**Étant donné** une heure de fin antérieure ou égale à l'heure de début, ou aucun jour coché
**Quand** je valide la ligne
**Alors** elle est refusée avec l'erreur sous la cellule

**Étant donné** un type de cours
**Quand** je le supprime
**Alors** un `AlertDialog` demande confirmation

### Story 2.4 : Gérer les professeurs et leurs niveaux

En tant que Responsable planning,
je veux décrire chaque professeur avec ses niveaux et son volume habituel,
afin que l'outil sache qui peut enseigner quoi, et combien.

**Acceptance Criteria:**

**Étant donné** l'onglet Professeurs (UX-DR13)
**Quand** j'ajoute une ligne
**Alors** elle comporte le nom, le sélecteur de niveaux et le volume habituel par mois, stockés dans `teacher` (`allowed_levels`, `preferred_levels`, `planned_minutes`)
**Et** le tableau suit le comportement des tableaux de configuration (UX-DR11)

**Étant donné** le sélecteur de niveaux (UX-DR14)
**Quand** je clique sur une pastille
**Alors** elle passe de « non autorisé » à « autorisé », puis à « préféré » (★), puis revient à « non autorisé »
**Et** un niveau préféré est toujours autorisé ; le serveur refuse un niveau préféré non autorisé (FR5)
**Et** au clavier, les flèches changent de pastille et `Espace` change l'état

**Étant donné** un professeur
**Quand** je choisis « Archiver » dans le menu de sa ligne
**Alors** il disparaît de la liste, réapparaît avec la case « Afficher les archivés » et porte la mention « (archivé) » (FR5, UX-DR33)
**Et** un professeur n'est jamais supprimé (AD-14)

**Étant donné** un professeur archivé
**Quand** l'exploitant lance le cas d'usage d'anonymisation
**Alors** son nom est remplacé et son historique conservé (RGPD, AD-14)

**Étant donné** les données d'un professeur
**Quand** on les inspecte
**Alors** il n'existe aucun champ de coordonnées (NFR10)

### Story 2.5 : Saisir les indisponibilités récurrentes sur une grille

En tant que Responsable planning,
je veux dessiner les indisponibilités récurrentes d'un professeur sur une grille de la semaine,
afin de dire en quelques gestes quand il ne peut jamais enseigner.

**Acceptance Criteria:**

**Étant donné** un professeur sans indisponibilité
**Quand** je regarde sa ligne
**Alors** elle affiche « Toujours disponible » : un professeur est disponible par défaut (FR6)

**Étant donné** la ligne d'un professeur
**Quand** je clique sur « Indisponibilités »
**Alors** un `Sheet` s'ouvre avec une grille du lundi au samedi, de 7 h à 22 h, par tranches de 30 minutes (UX-DR15, FR6)
**Et** les horaires des types de cours existants s'affichent en hachures comme repères

**Étant donné** la grille
**Quand** je fais glisser la souris depuis une cellule vide
**Alors** toutes les cellules parcourues deviennent indisponibles ; depuis une cellule indisponible, elles redeviennent disponibles ; un clic n'agit que sur une cellule
**Et** « Copier le lundi sur toute la semaine » et « Tout effacer » fonctionnent

**Étant donné** des modifications non enregistrées
**Quand** je ferme le `Sheet`
**Alors** une confirmation me prévient
**Et** « Enregistrer » stocke les créneaux dans `weekly_unavailability` (minutes entières, jours ISO) et met à jour le résumé de la ligne (« Indisponible : mar. 9 h–12 h », « + N » au-delà de deux plages)

**Étant donné** l'usage au clavier
**Quand** je parcours la grille
**Alors** les flèches déplacent la cellule active, `Espace` coche, `Maj`+flèches étend la sélection, et chaque cellule est annoncée sous la forme « Mardi 9 h–9 h 30, indisponible » (UX-DR36)

### Story 2.6 : Charger et corriger les jours fériés

En tant que Responsable planning,
je veux que les jours fériés officiels de mon pays se chargent tout seuls et que je puisse les corriger,
afin de ne jamais planifier une séance un jour de fermeture.

**Acceptance Criteria:**

**Étant donné** un établissement réglé sur la France, zone `metropole`
**Quand** j'ouvre l'onglet Jours fériés pour 2027
**Alors** le serveur charge les dates depuis `calendrier.api.gouv.fr/jours-feries/metropole` une seule fois pour (pays, année), et les stocke dans `holiday_load` avec la source et la date de consultation (FR3, AD-12)
**Et** la liste affiche « Source : calendrier.api.gouv.fr, consulté le … »

**Étant donné** un autre pays
**Quand** l'année est chargée
**Alors** la source gouvernementale est utilisée si elle existe (CSV du Cabinet Office pour le Japon), sinon python-holidays, qui ne retient que les jours fériés nationaux (régions : story suivante)

**Étant donné** la liste d'une année (UX-DR17)
**Quand** j'ajoute, supprime ou corrige une date
**Alors** la correction est stockée à part, indexée par date, et prime toujours sur la source ; chaque date indique son origine (« Source officielle », « Ajouté à la main », « Corrigé »)
**Et** « Recharger depuis la source » met à jour la liste en conservant les corrections ; la liste effective vient de la seule fonction `effective(année)`

**Étant donné** une source injoignable
**Quand** le chargement échoue
**Alors** un bandeau Attention affiche « Source indisponible (dernière consultation : …). La saisie manuelle reste possible. », et la saisie manuelle reste active
**Et** les adaptateurs sont testés avec des réponses enregistrées, sans appel réseau en CI

### Story 2.8 : Charger les jours fériés d'une région

En tant que Responsable planning,
je veux choisir la région de mon établissement (Land, communauté autonome, État, province…),
afin que les jours fériés régionaux se chargent avec les jours nationaux.

**Acceptance Criteria:**

**Étant donné** l'onglet Réglages et un pays qui a des régions
**Quand** je choisis une région ISO 3166-2 (DE-BY, ES-CT, US-CA, CA-QC, AU-NSW…)
**Alors** elle est enregistrée ; la zone française devient un cas de ce réglage

**Étant donné** une région réglée
**Quand** l'année est chargée
**Alors** python-holidays ajoute les jours fériés de la région aux jours nationaux
**Et** un changement de région charge une nouvelle liste en gardant les corrections manuelles

*Ajoutée le 2026-12-06 (décision de Julien, story 2.6) ; les fêtes municipales restent manuelles.*

### Story 2.9 : Régler le pas de saisie des horaires (30 min ou 1 h)

En tant que Responsable planning,
je veux choisir si les horaires se saisissent par tranches de 30 minutes ou d'une heure,
afin que la grille des indisponibilités et les absences suivent le rythme de mon établissement.

**Acceptance Criteria:**

**Étant donné** l'onglet Réglages
**Quand** je règle « Pas de saisie des horaires »
**Alors** je choisis 30 min ou 1 h (30 min par défaut) pour tout l'établissement (`time_step_minutes`) ; une autre valeur est refusée (`PAS_HORAIRE_INVALIDE`)

**Étant donné** le pas réglé à 1 h
**Quand** j'ouvre la grille des indisponibilités ou saisis les heures d'une absence (2.7)
**Alors** elles suivent ce pas (15 lignes de 7 h à 22 h) et le serveur refuse une valeur non alignée

**Étant donné** des plages enregistrées sur une demi-heure
**Quand** je passe à 1 h
**Alors** le changement est refusé (`PAS_HORAIRE_INCOMPATIBLE`, nombre de professeurs concernés) ; rien n'est arrondi en silence

*Ajoutée le 2026-12-06 (décision de Julien, story 2.5) ; à faire avant la 2.7.*

### Story 2.7 : Saisir les congés et les absences d'un professeur

En tant que Responsable planning,
je veux noter à l'avance les congés et les absences ponctuelles d'un professeur, à n'importe quelles dates,
afin que l'outil ne lui attribue aucune séance à ces moments-là, quel que soit le mois.

**Acceptance Criteria:**

**Étant donné** la ligne de Sophie dans Établissement › Professeurs
**Quand** je clique sur « Absences »
**Alors** un `Sheet` affiche ses absences (à venir d'abord, passées repliées) et un bouton « + Absence » (UX-DR13, UX-DR21)
**Et** il n'existe aucun champ motif, et rien ne distingue un congé d'une indisponibilité ponctuelle (NFR10)

**Étant donné** « + Absence » et le choix « Un jour »
**Quand** je choisis le mercredi 10 mars sans rien changer d'autre
**Alors** l'absence couvre la journée entière (`0` → `1440`) et s'affiche « mer. 10 mars · journée » (FR7)
**Et** si je décoche « Journée entière », je saisis une heure de début et une heure de fin (« mer. 10 mars · 9 h–12 h »)

**Étant donné** le choix « Une période » du 3 au 14 mars
**Quand** je valide sans rien changer d'autre
**Alors** l'absence couvre les journées entières du 3 au 14 mars (« 3–14 mars »)
**Et** si je décoche « Journée entière » sur le 3 mars, l'outil me demande l'heure de départ (« Part à 13:00 ») ; sur le 14 mars, l'heure de retour (« Revient à 13:00 ») ; l'absence est stockée `(2027-03-03, 780) → (2027-03-14, 780)` (AD-10)

**Étant donné** une période qui commence en mars et finit en avril
**Quand** je l'enregistre
**Alors** elle est acceptée et stockée une seule fois dans `absence`, rattachée au professeur et non au mois (AD-18)

**Étant donné** une fin qui ne suit pas le début (même jour, ou retour avant le départ)
**Quand** je valide
**Alors** l'absence est refusée avec un code (`ABSENCE_INVALIDE`) et l'erreur sous le champ concerné

**Étant donné** une absence
**Quand** je clique sur sa puce
**Alors** je peux la modifier ou la supprimer ; la suppression demande confirmation (`AlertDialog`) et un Toast « Annuler » permet la restauration exacte


### Story 2.11 : Choisir le format de saisie des dates

En tant que Responsable planning,
je veux choisir si je saisis les dates en JJ/MM/AAAA ou en AAAA/MM/JJ,
afin de taper les dates comme on le fait dans mon pays.

**Acceptance Criteria:**

**Étant donné** l'onglet Réglages
**Quand** je règle « Format de saisie des dates »
**Alors** je choisis JJ/MM/AAAA ou AAAA/MM/JJ (JJ/MM/AAAA par défaut) pour tout l'établissement (`date_input_format`) ; une autre valeur est refusée (`FORMAT_DATE_INVALIDE`)

**Étant donné** le format AAAA/MM/JJ
**Quand** je saisis une date (absence, jour férié ajouté ou corrigé)
**Alors** le champ attend ce format (« 2027/03/10 ») et une date mal formée est signalée sous le champ avant tout envoi ; le serveur continue de recevoir des dates ISO

**Étant donné** une date affichée hors d'un champ (puces, listes)
**Quand** je regarde la page
**Alors** elle garde sa forme lisible (« mer. 10 mars ») : seul le champ de saisie suit le réglage

*Ajoutée le 2026-12-07 (décision de Julien, pendant la story 2.7) ; à faire juste après la 2.7. Le champ natif `<input type="date">` suit la langue du navigateur et ne peut pas imposer un format : il faut un champ de saisie dédié, partagé par le formulaire d'absence (2.7) et les jours fériés (2.6).*

### Story 2.10 : Gérer les jours travaillés exceptionnels

En tant que Responsable planning,
je veux connaître les samedis ou dimanches déclarés travaillés par l'État (en Chine notamment),
afin que le planning en tienne compte.

**Acceptance Criteria:**

**Étant donné** un pays qui déplace des jours ouvrés (Chine, 调休)
**Quand** l'année est chargée
**Alors** l'onglet Jours fériés montre aussi les jours travaillés exceptionnels, avec leur origine, corrigeables à la main comme les fériés

**Étant donné** la génération (epic 4)
**Quand** un jour travaillé exceptionnel tombe un jour sans cours habituel
**Alors** la règle retenue dans la spec est appliquée

**Règle retenue** (décision de Julien, 2026-12-10, option B) : un jour travaillé exceptionnel tombé un jour sans cours habituel (dimanche, ou samedi sans type de cours) n'ajoute aucune séance d'office. Dans « Fériés et rattrapages » (story 3.6), il est proposé comme date candidate pour replacer les séances retirées par un férié ; le Responsable décide mois par mois. Un jour travaillé qui a déjà des cours habituels les garde tels quels. Le mois copie à sa création les jours travaillés effectifs de ses dates, comme les fériés (AD-18).

*Ajoutée le 2026-12-06 (décision de Julien, story 2.6) ; à faire avant l'epic 4.*

## Epic 3 : Préparer un mois

Le Responsable planning crée un mois autonome, y place ses sessions et ses groupes, ajuste les professeurs du mois et leurs absences, puis règle le rattrapage des jours fériés. À la fin de l'epic, le mois est prêt à être généré.

### Story 3.1 : Créer un mois et ses sessions

En tant que Responsable planning,
je veux créer le mois de mars en choisissant les types de cours qui s'y déroulent,
afin de disposer d'un mois de planification autonome, indépendant de février.

**Acceptance Criteria:**

**Étant donné** la page Mois de planification sans aucun mois, et une configuration terminée
**Quand** je l'ouvre
**Alors** elle affiche « Aucun mois de planification. Créer un mois. » (UX-DR33)
**Et** « Créer un mois » reste désactivé tant qu'il n'existe pas au moins une salle, un type de cours et un professeur actif, avec la raison affichée

**Étant donné** le dialogue Créer un mois (UX-DR18)
**Quand** je choisis mars 2027 et coche Intensif matin et Cours du soir
**Alors** chaque session propose comme date de début le premier jour prévu par ses horaires dans le mois, et affiche sa date de fin, déduite de la durée de session, en lecture seule (FR8)
**Et** les mois qui existent déjà sont grisés avec « Déjà créé »

**Étant donné** la validation du dialogue
**Quand** le mois est créé
**Alors** le cas d'usage copie dans les tables du mois, en une seule transaction : les professeurs actifs (présence, niveaux autorisés et préférés, volume, indisponibilités récurrentes), le seuil, les jours fériés et les jours travaillés exceptionnels effectifs des dates du mois et, pour chaque session, les horaires de son type de cours (AD-18) ; les absences ne sont pas copiées
**Et** les professeurs archivés ne sont pas copiés ; une session qui sortirait du mois est refusée (`SESSION_HORS_MOIS`)

**Étant donné** une année dont les jours fériés n'ont jamais été chargés
**Quand** je crée le mois
**Alors** la création est refusée (`JOURS_FERIES_NON_CHARGES`), sauf si je confirme explicitement une saisie manuelle (AD-12)

**Étant donné** un mois créé
**Quand** je l'ouvre
**Alors** la page affiche l'en-tête (nom du mois, statut « En préparation » calculé par le serveur, bouton « Générer le planning » désactivé avec sa raison) et les onglets Groupes · Professeurs du mois · Fériés et rattrapages · Planning, avec leur état ; l'onglet ouvert est dans l'URL (UX-DR7, UX-DR8, UX-DR9)
**Et** la liste des mois affiche chaque mois avec son statut

**Étant donné** une modification ultérieure de l'établissement (volume habituel, horaires d'un type de cours)
**Quand** j'ouvre le mois existant
**Alors** ses valeurs n'ont pas changé (AD-18)

### Story 3.2 : Composer les groupes avec des noms automatiques

En tant que Responsable planning,
je veux ajouter un groupe d'un niveau donné en un clic, déjà nommé,
afin de composer les groupes du mois sans rien taper.

**Acceptance Criteria:**

**Étant donné** l'onglet Groupes d'un mois (UX-DR19)
**Quand** je l'ouvre
**Alors** il affiche un tableau par session, avec le nom et le niveau de chaque groupe, modifiables dans la ligne (FR9, UX-DR11)
**Et** une session sans groupe rend l'onglet « bloquant » et explique pourquoi le bouton Générer est désactivé (UX-DR8)

**Étant donné** la rangée de boutons « + A1 »… « + C2 » d'une session
**Quand** je clique sur « + A1 » alors que A1.1 et A1.2 existent déjà dans le mois
**Alors** le groupe A1.3, de niveau A1, est créé (table `class_group`) et s'affiche avec « ✓ Enregistré »
**Et** la numérotation compte les groupes de ce niveau dans tout le mois, toutes sessions confondues

**Étant donné** un nom de groupe
**Quand** je le modifie
**Alors** il doit rester unique dans le mois ; le niveau, lui, reste A1 à C2 (pas de sous-niveaux)

**Étant donné** le dialogue Créer un mois et un mois précédent existant
**Quand** l'option « Reprendre les groupes du mois précédent » est cochée (par défaut)
**Alors** les groupes du mois précédent (nom, niveau, type de cours) sont copiés dans les sessions correspondantes, jamais leurs affectations (AD-18)

**Étant donné** un groupe
**Quand** je le supprime
**Alors** un `AlertDialog` demande confirmation avant la suppression
**Et** le cas d'un groupe déjà planifié (nombre de séances, suppression explicite des affectations) est ajouté par la story 4.5, quand les affectations existent

### Story 3.3 : Ajuster les professeurs pour le mois

En tant que Responsable planning,
je veux ajuster le volume et les indisponibilités récurrentes d'un professeur pour ce mois seulement,
afin de tenir compte d'un changement ponctuel sans toucher à ses valeurs habituelles.

**Acceptance Criteria:**

**Étant donné** l'onglet Professeurs du mois (UX-DR20)
**Quand** je l'ouvre
**Alors** il affiche une ligne par professeur copié : interrupteur « Ce mois-ci », volume du mois, résumé des indisponibilités du mois avec le bouton « Indisponibilités », heures disponibles et absences
**Et** les valeurs viennent des tables du mois (`month_teacher`, `month_unavailability`), pas de l'établissement (AD-18)

**Étant donné** le volume de Karim, 32 h habituellement
**Quand** je le passe à 24 h
**Alors** la cellule affiche « 24 h » avec la marque « modifié pour ce mois » et le lien « Habituel : 32 h · Reprendre l'habituel »
**Et** « Reprendre l'habituel » recopie la valeur actuelle de l'établissement pour cette ligne seulement

**Étant donné** le bouton « Indisponibilités » d'une ligne
**Quand** j'enregistre la grille (même composant que la story 2.5)
**Alors** seules les indisponibilités du mois changent, sauf si je coche « Enregistrer aussi comme indisponibilités habituelles », décochée par défaut

**Étant donné** l'interrupteur « Ce mois-ci » désactivé
**Quand** je l'enregistre
**Alors** le professeur n'est pas proposé pour ce mois

**Étant donné** la colonne Heures disponibles
**Quand** elle est calculée par le serveur
**Alors** elle donne les heures du mois où le professeur pourrait enseigner : les créneaux des types de cours des sessions du mois, moins ses indisponibilités récurrentes, les jours fériés et ses absences
**Et** si elles sont inférieures au volume du mois, la ligne passe en Attention (« 32 h disponibles pour 40 h prévues ») et l'onglet aussi, sans bloquer la génération

### Story 3.4 : Voir et ajouter les absences dans le mois

En tant que Responsable planning,
je veux voir dans le mois les absences de chaque professeur et pouvoir en ajouter sans quitter le mois,
afin que l'outil ne lui attribue aucune séance à ces moments-là.

**Acceptance Criteria:**

**Étant donné** la ligne de Sophie dans Professeurs du mois
**Quand** des absences saisies sur sa fiche recoupent le mois
**Alors** elles s'affichent en puces, entières dans la puce (« 28 févr. – 3 mars ») et limitées aux dates du mois pour le calcul (AD-18)

**Étant donné** « + Absence » sur la ligne
**Quand** je l'utilise
**Alors** le même formulaire que la story 2.7 s'ouvre en `Popover` (« Un jour » ou « Une période », journée entière par défaut, heures aux bornes), avec des dates non limitées au mois (FR7, UX-DR21)
**Et** l'absence est enregistrée sur la fiche du professeur (table `absence`) et apparaît aussi dans Établissement › Professeurs

**Étant donné** une absence enregistrée le mercredi 10 mars, journée entière
**Quand** le `Popover` se ferme
**Alors** la ligne affiche la puce « mer. 10 mars · journée », et les heures disponibles de Sophie diminuent en conséquence

**Étant donné** une absence
**Quand** je clique sur sa puce
**Alors** je peux la modifier ou la supprimer
**Et** le remplacement qu'elle déclenche dans un mois déjà généré relève de la story 7.4

### Story 3.5 : Calculer les séances et voir celles qu'un férié retire

En tant que Responsable planning,
je veux voir les séances que le jour férié du 18 mars supprime,
afin de décider comment rattraper les heures perdues.

**Acceptance Criteria:**

**Étant donné** les horaires figés de chaque session et les jours fériés du mois
**Quand** le serveur calcule les séances
**Alors** `domain/lessons` les produit par une fonction pure, avec la clé `(group_id, date, start_minute)` et sans les jours fériés (FR10, AD-11)
**Et** des tests unitaires couvrent ce calcul (fériés, bornes de session, mois de 28 à 31 jours)

**Étant donné** le jeudi 18 mars férié
**Quand** j'ouvre l'onglet Fériés et rattrapages (UX-DR22)
**Alors** il affiche « Jeudi 18 mars : férié · 9 séances retirées », puis une ligne par groupe touché avec ses séances retirées et ses heures perdues
**Et** la liste des jours fériés du mois apparaît en rappel, en lecture seule

**Étant donné** un mois sans jour férié
**Quand** j'ouvre l'onglet
**Alors** il affiche que rien n'est à rattraper, et l'onglet est « terminé »

### Story 3.6 : Choisir le mode de rattrapage

En tant que Responsable planning,
je veux choisir pour chaque groupe touché entre une séance en fin de session et l'allongement des autres séances,
afin que mes groupes reçoivent leurs heures malgré le jour férié.

**Acceptance Criteria:**

**Étant donné** une ligne de groupe touché
**Quand** je choisis « En fin de session » ou « Par allongement » dans le choix segmenté
**Alors** le choix est stocké dans `makeup_choice`, et la colonne Résultat est recalculée par le serveur : « Rattrapé en totalité » ou « 1 h 30 manquante » (FR17)
**Et** aucun mode n'est choisi par défaut ; tant qu'un groupe touché n'a pas de mode, l'onglet est « bloquant »

**Étant donné** le mode « En fin de session »
**Quand** le serveur calcule les séances
**Alors** une séance est ajoutée au prochain jour prévu par les horaires après la dernière séance, à l'intérieur du mois ; s'il n'y a plus de jour possible dans le mois, les heures sont comptées comme manquantes

**Étant donné** le mode « Par allongement »
**Quand** le serveur calcule les séances
**Alors** les heures perdues sont réparties sur les autres séances de la session, de 30 minutes au plus par séance (C-7), d'abord dans la même semaine ; seule l'heure de fin change (AD-11)
**Et** la répartition est déterministe, définie une seule fois dans `domain/lessons` et couverte par des tests (formule décidée dans cette story)

**Étant donné** le bouton « Appliquer à tous les groupes touchés »
**Quand** je l'utilise après avoir choisi un mode
**Alors** ce mode est appliqué à tous les groupes touchés
**Et** un groupe ajouté plus tard et touché par un férié remet l'onglet à « à faire » (UX-DR22)

**Étant donné** des heures manquantes
**Quand** elles existent
**Alors** elles apparaissent comme un avertissement `{code, params}` non bloquant sur la ligne et dans l'état de l'onglet (AD-11)

**Étant donné** un jour travaillé exceptionnel du mois tombé un jour sans cours habituel (story 2.10, option B)
**Quand** je règle le rattrapage d'un groupe touché
**Alors** ce jour est proposé comme date candidate pour replacer les séances retirées par le férié ; rien n'y est placé sans mon choix, mois par mois


### Story 3.7 : Décaler un férié au dernier moment dans un mois créé

En tant que Responsable planning,
je veux corriger la date d'un férié dans un mois déjà créé ou généré (Aïd confirmé la veille),
afin que le planning suive la date réelle sans tout refaire.

**Acceptance Criteria:**

**Étant donné** un mois créé dont un férié « à confirmer » change de date
**Quand** je le décale ou le confirme dans « Fériés et rattrapages »
**Alors** le mois est mis à jour sans changer l'établissement ; une correction faite ensuite dans l'établissement est signalée dans le mois, avec « Reprendre la date de l'établissement »

**Étant donné** un mois généré
**Quand** le férié change de date
**Alors** les séances du nouveau jour sont signalées et leur déplacement ou leur rattrapage est proposé (epic 7) ; celles de l'ancien jour redeviennent possibles

*Ajoutée le 2026-12-06 (besoin soulevé par Julien : date de l'Aïd connue quelques jours avant).*

### Story 3.8 : Ajouter ou retirer une session, supprimer un mois en préparation

En tant que Responsable planning,
je veux ajouter une session oubliée à un mois déjà créé, en retirer une, ou supprimer un mois encore en préparation,
afin de corriger une erreur de création sans tout refaire.

**Acceptance Criteria:**

**Étant donné** l'onglet Groupes d'un mois en préparation
**Quand** j'ajoute une session (« + Session ») pour un type de cours qui n'en a pas encore dans le mois
**Alors** la ligne est la même que dans le dialogue Créer un mois (date de début par défaut, modifiable dans le mois, date de fin en lecture seule) et les horaires du type de cours sont copiés au moment de l'ajout (AD-18)
**Et** une session qui sortirait du mois est refusée (`SESSION_HORS_MOIS`)

**Étant donné** une session du mois
**Quand** je la retire
**Alors** un `AlertDialog` demande confirmation en indiquant le nombre de groupes retirés avec elle
**Et** un mois sans session reste possible : « aucune session » bloque alors la génération (UX-DR8)

**Étant donné** un mois en préparation (jamais généré)
**Quand** je le supprime depuis son en-tête ou la liste des mois
**Alors** un `AlertDialog` demande confirmation, puis toutes ses données (sessions, groupes, professeurs du mois, fériés copiés) sont supprimées en une transaction, et le mois redevient disponible dans le dialogue Créer un mois
**Et** la suppression n'est pas proposée pour un mois généré ou exporté

*Ajoutée le 2026-12-11 (décision 4B de Julien pendant la planification de la story 3.1 : aucune story ne permettait de rattraper une session oubliée).*

## Epic 4 : Générer un planning conforme

Le Responsable planning lance la génération d'un mois préparé, suit ou annule le calcul, et obtient un planning complet, vérifié indépendamment, qu'il consulte dans un tableau filtrable, avec la charge de chaque professeur. Les stories suivent l'ordre vérificateur → solveur → préférences → tableau → suivi des changements → charge.

### Story 4.1 : Vérifier tout planning contre les huit règles

En tant que Responsable planning,
je veux que chaque planning soit contrôlé par un vérificateur indépendant du calcul,
afin d'avoir la certitude qu'aucune règle stricte n'est jamais violée (NFR1).

**Acceptance Criteria:**

**Étant donné** le module `domain/verifier`
**Quand** il reçoit les tables d'un mois et ses affectations (`lesson_assignment`, `group_room_assignment`, créées par cette story)
**Alors** il renvoie la liste des violations `{code, params}` de C-1 à C-8 (codes préfixés `C1_`…`C8_`), plus `SEANCE_INEXISTANTE` pour une affectation dont la séance n'existe plus (FR12, FR14, AD-4, AD-11)
**Et** il n'importe ni le solveur ni la base ; chaque contrainte a ses tests unitaires, dont le cas autorisé de deux séances qui se touchent (10 h–12 h puis 12 h–14 h)

**Étant donné** la charge d'un professeur
**Quand** elle est calculée
**Alors** `domain/workload.assigned_minutes` est la seule fonction de charge, allongements compris, et C-6 se teste en entiers : `assigned × 100 ≤ planned × (100 + pct)` (AD-4)

**Étant donné** l'empreinte d'un mois
**Quand** `domain/fingerprint` la calcule
**Alors** elle porte sur les entrées du mois en JSON canonique versionné `v1:` puis SHA-256, sans les affectations, les verrous, les noms, les horodatages ni la source des jours fériés (AD-5)

**Étant donné** une lecture du statut d'un mois
**Quand** la SPA le demande
**Alors** le serveur relance le vérificateur sur les données actuelles et calcule le statut dans l'ordre de priorité de l'UX ; aucun statut de conformité n'est stocké (AD-5)

### Story 4.2 : Lancer la génération et suivre le calcul

En tant que Responsable planning,
je veux lancer la génération du mois et suivre son avancement,
afin d'obtenir en moins de 2 minutes un planning complet qui respecte toutes les règles.

**Acceptance Criteria:**

**Étant donné** un mois sans onglet bloquant
**Quand** je clique sur « Générer le planning » (UX-DR27)
**Alors** le serveur crée un `generation_run` (`en_attente` puis `en_cours`), construit un `ProblemSnapshot` figé à partir des seules tables du mois, et lance CP-SAT dans un processus séparé (FR11, AD-7)
**Et** toutes les sessions du mois sont résolues ensemble, avec C-1 à C-8 en contraintes dures, séances de rattrapage comprises (FR12, FR18, AD-8)
**Et** un jour travaillé exceptionnel (story 2.10) n'ajoute aucune séance d'office : tombé un jour sans cours habituel, il ne porte que les rattrapages choisis dans « Fériés et rattrapages » ; avec des cours habituels, il les garde tels quels

**Étant donné** le calcul en cours
**Quand** l'onglet Planning est affiché
**Alors** la carte de calcul montre un indicateur indéterminé, le temps écoulé, « Jusqu'à 2 minutes » et « Annuler » (UX-DR28)
**Et** la SPA interroge le run toutes les 2 s au niveau de l'application ; si je quitte la page, le mois affiche « Calcul en cours » dans la liste, et un Toast annonce le résultat sur n'importe quelle page

**Étant donné** un planning rendu par le solveur
**Quand** il est revérifié par `domain/verifier` avant écriture
**Alors** s'il est conforme, une seule transaction remplace toutes les affectations non verrouillées du mois, et le run passe à `réussie` avec son empreinte et son snapshot (AD-6, AD-5)
**Et** sinon le run passe à `échouée` avec `SOLVEUR_INCOHERENT` et rien n'est écrit ; jamais un planning partiel n'est présenté comme valide

**Étant donné** aucune solution
**Quand** le solveur conclut à l'infaisabilité
**Alors** le run passe à `infaisable`, le mois prend le statut « Infaisable » et l'onglet Diagnostic remplace l'onglet Planning, avec le message « Aucun planning ne respecte toutes les règles » ; le détail des causes relève de l'epic 6

**Étant donné** « Annuler », la limite de 5 min ou un redémarrage
**Quand** l'un d'eux survient
**Alors** l'annulation arrête le processus sans toucher aux affectations (`annulée`) ; la limite sans solution donne `échouée` (`DELAI_DEPASSE`, « Le calcul n'a pas pu aboutir. Réessayer. ») ; au démarrage, tout run `en_cours` passe à `échouée`
**Et** une seule génération tourne à la fois (index unique partiel), et toute écriture sur le mois pendant le calcul est refusée (`409 GENERATION_EN_COURS`)

### Story 4.3 : Retenir le meilleur planning selon les préférences

En tant que Responsable planning,
je veux que, parmi les plannings valides, l'outil choisisse celui qui respecte le mieux les préférences dans l'ordre convenu,
afin d'obtenir des charges équilibrées et des groupes stables sans retouche.

**Acceptance Criteria:**

**Étant donné** `domain/preferences`
**Quand** les scores sont définis
**Alors** P-4 (écart au volume prévu), P-2 (même professeur pour un groupe), P-3 (trous dans la journée) et P-1 (niveaux préférés) sont des fonctions entières définies une seule fois ; la formule exacte de chacune est décidée et documentée dans cette story (FR13, AD-8)

**Étant donné** le modèle CP-SAT
**Quand** il optimise
**Alors** l'optimisation est lexicographique : P-4, puis P-2, puis P-3, puis P-1, chaque niveau étant figé avant le suivant ; le run enregistre si l'optimum de chaque niveau est prouvé
**Et** un test recalcule les scores du planning rendu avec `domain/preferences` et vérifie l'égalité avec ceux du solveur, ainsi que l'égalité de la charge calculée par le solveur et par le domaine

**Étant donné** le jeu de référence `tests/fixtures/reference/` (15 professeurs, 20 groupes, matin et soir)
**Quand** la CI le génère
**Alors** la génération se termine en moins de 2 minutes, et l'optimum de chaque niveau est prouvé (NFR2)

**Étant donné** la limite atteinte avec un planning valide mais sans optimum prouvé
**Quand** le run se termine
**Alors** il passe à `réussie` avec l'avertissement `OPTIMISATION_NON_TERMINEE`, que la SPA affiche discrètement (AD-7)

### Story 4.4 : Consulter le planning dans un tableau filtrable

En tant que Responsable planning,
je veux voir toutes les séances du mois dans un tableau que je trie et filtre comme dans Excel,
afin de contrôler d'un coup d'œil qui enseigne quoi, où et quand.

**Acceptance Criteria:**

**Étant donné** un mois généré
**Quand** j'ouvre l'onglet Planning
**Alors** le tableau affiche une ligne par séance (date, jour, horaire, type de cours, groupe, niveau, professeur, salle), construite à partir de la seule projection `PlanningView` (UX-DR23, AD-13)
**Et** le tri par défaut est la date, puis l'heure, puis le groupe ; chaque colonne est triable, avec `aria-sort`

**Étant donné** la barre de filtres
**Quand** je filtre par professeur, salle, groupe, type de cours, semaine ou « violations seulement »
**Alors** le tableau se met à jour, le nombre de séances est annoncé, et les filtres et le tri sont conservés dans l'URL (AD-17)
**Et** sans résultat, le tableau affiche « Aucune séance ne correspond aux filtres. Effacer les filtres. »

**Étant donné** les vues prédéfinies
**Quand** je choisis Générale, Par professeur ou Par salle
**Alors** le tableau se regroupe en conséquence, avec un sous-total d'heures par professeur

**Étant donné** 800 lignes
**Quand** je fais défiler
**Alors** le défilement est virtualisé et l'en-tête reste collant, sans défilement horizontal à 1280 px
**Et** l'affichage du planning prend moins de 5 s sur le jeu de référence (NFR3)

**Étant donné** le clavier
**Quand** j'utilise les flèches
**Alors** la cellule active porte un contour de 2 px et la ligne sélectionnée un liseré ; `/` place le curseur dans la barre de filtres

**Étant donné** le bandeau de conformité (UX-DR26)
**Quand** la dernière vérification est à 0 violation
**Alors** il affiche « 0 violation · vérifié à 14 h 32 » ; avec des violations, il affiche leur nombre et « Voir les violations », qui active le filtre, et les lignes en cause sont marquées

### Story 4.5 : Être prévenu quand les données changent après la génération

En tant que Responsable planning,
je veux savoir si une modification faite après la génération rend le planning non conforme,
afin de ne jamais diffuser un planning périmé.

**Acceptance Criteria:**

**Étant donné** un mois généré
**Quand** j'enregistre une modification qui touche le mois (indisponibilité, absence saisie dans le mois ou sur la fiche du professeur et qui recoupe le mois, groupe, session, jour férié, seuil)
**Alors** la vérification automatique se relance à la lecture suivante du statut (AD-5)
**Et** à 0 violation, le statut « Généré · conforme » est conservé, et le bandeau passe en variante Attention : « Des données ont changé depuis la génération (1 groupe ajouté). 0 violation. Relancer la génération pour optimiser. »

**Étant donné** des violations après la modification
**Quand** le statut est recalculé
**Alors** le mois passe à « À revoir » et le bandeau affiche les violations

**Étant donné** le détail du changement
**Quand** le serveur le calcule
**Alors** il compare l'empreinte actuelle à celle du dernier run `réussie`, et décrit la différence avec le snapshot stocké (« 1 groupe ajouté »)

**Étant donné** une salle utilisée par un groupe planifié
**Quand** je la supprime dans l'Établissement
**Alors** l'`AlertDialog` précise « Salle 3 est utilisée dans le planning de mars 2027 (24 séances) », et la suppression retire explicitement les affectations concernées (FR1, AD-6)

**Étant donné** un groupe déjà planifié
**Quand** je le supprime dans l'onglet Groupes
**Alors** l'`AlertDialog` indique le nombre de séances concernées, et le cas d'usage supprime explicitement leurs affectations dans la même transaction (AD-6)

**Étant donné** une session déjà planifiée
**Quand** je modifie ses horaires
**Alors** un `AlertDialog` prévient que toutes ses affectations seront supprimées, et le cas d'usage les supprime après confirmation (AD-11)

**Étant donné** un planning existant
**Quand** je relance la génération
**Alors** une confirmation indique « Les affectations non verrouillées seront recalculées. {professeurs} professeurs et {salles} salles verrouillés seront conservés. » (UX-DR27)

### Story 4.6 : Voir la charge de chaque professeur

En tant que Responsable planning,
je veux voir, à côté du planning, la charge de chaque professeur par rapport à son volume prévu,
afin de repérer d'un coup d'œil le sous-emploi et le sur-emploi.

**Acceptance Criteria:**

**Étant donné** l'onglet Planning d'un mois généré
**Quand** le panneau de charge est ouvert (non modal, UX-DR29)
**Alors** il affiche par professeur : heures affectées, volume prévu, écart en heures et en %, marge restante avant le seuil, calculés par `domain/workload` (FR23)
**Et** chaque professeur porte un badge avec icône et libellé : Sous-emploi, Conforme ou Sur-emploi ; la règle de la bande « Conforme » (égalité stricte ou tolérance) est décidée dans cette story

**Étant donné** la largeur d'écran
**Quand** elle est d'au moins 1440 px
**Alors** le panneau est ouvert par défaut à côté du tableau ; entre 1280 et 1439 px, il est fermé par défaut et se superpose sans voile quand on l'ouvre

**Étant donné** un clic sur un professeur du panneau
**Quand** il a lieu
**Alors** le tableau se filtre sur ses séances

**Étant donné** le lecteur d'écran
**Quand** il lit une ligne
**Alors** il annonce l'état en texte (« Sur-emploi, 2 h au-dessus du prévu ») (UX-DR36)

## Epic 5 : Exporter et diffuser

Le Responsable planning exporte le planning vérifié en Excel et en PDF, selon trois vues, et sait ce qu'il a déjà diffusé. L'export est impossible en cas de violation. Le parcours UJ-1 est alors complet.

### Story 5.1 : Exporter le planning en Excel

En tant que Responsable planning,
je veux exporter le planning en fichier Excel, en vue générale, par professeur ou par salle,
afin de le transmettre à l'accueil et à la direction dans un format que tout le monde sait ouvrir.

**Acceptance Criteria:**

**Étant donné** un mois généré à 0 violation
**Quand** je clique sur « Exporter » (UX-DR32)
**Alors** le dialogue Export propose le format (Excel ou PDF) et une ou plusieurs vues : Générale, Par professeur, Par salle
**Et** pour la vue Par professeur, une liste de cases permet de choisir les professeurs (tous par défaut)

**Étant donné** le format Excel
**Quand** je valide
**Alors** le serveur construit l'`ExportView` à partir de `PlanningView` (AD-13), puis `adapters/exports/xlsx` (XlsxWriter) produit un seul fichier avec un onglet par vue, et un onglet par professeur dans la vue Par professeur (FR24)
**Et** le fichier porte le nom et le logo de l'établissement, le mois, la vue et la mention « Vérifié : 0 violation · {date} » ; son nom suit le modèle `planning-{etablissement}-{AAAA-MM}-{vue}.xlsx` du catalogue

**Étant donné** l'export en cours
**Quand** le fichier se prépare
**Alors** le bouton affiche « Préparation du fichier… », puis le fichier se télécharge ; en cas d'échec, le dialogue reste ouvert avec « Le fichier n'a pas pu être créé. Réessayer. »
**Et** l'export prend moins de 5 s sur le jeu de référence (NFR3)

**Étant donné** une violation signalée par la vérification
**Quand** j'ouvre le dialogue
**Alors** le bouton Exporter est désactivé, avec l'explication et un lien vers les violations (FR26)
**Et** l'endpoint d'export relance lui-même le vérificateur et refuse l'export s'il trouve une violation, même appelé directement (AD-5)

**Étant donné** un export réussi
**Quand** il se termine
**Alors** un `export_record` est écrit (date, format, vues, empreinte des affectations)

### Story 5.2 : Exporter le planning en PDF

En tant que Responsable planning,
je veux exporter le planning en PDF imprimable,
afin d'envoyer à chaque professeur son emploi du temps et de l'afficher.

**Acceptance Criteria:**

**Étant donné** le dialogue Export et un mois à 0 violation
**Quand** je choisis PDF et une ou plusieurs vues
**Alors** `adapters/exports/pdf` (WeasyPrint) rend la même `ExportView` que l'Excel, au format A4 paysage, en un seul PDF, une vue après l'autre (FR25, AD-13)
**Et** la police libre Inter est intégrée ; Aptos n'est jamais intégrée

**Étant donné** la vue Par professeur avec deux professeurs cochés
**Quand** le PDF est produit
**Alors** il contient seulement leurs plannings, chacun commençant sur une nouvelle page

**Étant donné** le PDF
**Quand** on le compare à l'Excel pour la même vue
**Alors** les séances, les heures et les sous-totaux sont identiques, et un test le vérifie
**Et** les mêmes règles que la story 5.1 s'appliquent : en-tête de l'établissement, mention de vérification, nom de fichier, blocage en cas de violation, `export_record`, moins de 5 s

### Story 5.3 : Savoir ce qui a déjà été diffusé

En tant que Responsable planning,
je veux voir quand j'ai exporté le planning et s'il a changé depuis,
afin de savoir s'il faut renvoyer les fichiers.

**Acceptance Criteria:**

**Étant donné** un mois exporté
**Quand** j'ouvre la liste des mois ou l'en-tête du mois
**Alors** il porte la mention « Exporté le 26 février » à côté de son statut (UX-DR9)

**Étant donné** une affectation modifiée après le dernier export
**Quand** le statut est recalculé
**Alors** la mention devient « Exporté le 26 février · modifié depuis », en comparant l'empreinte des affectations du dernier `export_record` aux affectations actuelles (AD-5)

**Étant donné** un mois jamais exporté
**Quand** je l'ouvre
**Alors** aucune mention d'export n'apparaît

### Story 5.4 : Aligner la mise en page des exports sur le planning Excel actuel

En tant que Responsable planning,
je veux que les exports ressemblent au planning que l'accueil et les professeurs connaissent déjà,
afin qu'ils l'adoptent sans effort.

**Acceptance Criteria:**

**Étant donné** l'exemple du planning Excel actuel fourni par Julien (PRD §10, question 1)
**Quand** la mise en page est définie
**Alors** les colonnes, l'ordre, les en-têtes et la présentation des trois vues reprennent celles de l'exemple, sans changer `ExportView` (AD-13)
**Et** l'Excel et le PDF restent identiques sur le fond (test de la story 5.2)

**Étant donné** cette story
**Quand** l'exemple n'a pas encore été fourni
**Alors** elle reste bloquée, sans empêcher les stories 5.1 à 5.3 de fonctionner avec la mise en page par défaut

## Epic 6 : Comprendre et lever un blocage

Quand aucun planning n'est possible, le Responsable planning lit un diagnostic minimal en langage clair, suit une piste qui l'amène au bon champ, corrige, puis relance la génération (UJ-2), sans revenir à Excel (SM-3).

### Story 6.1 : Lire un diagnostic clair et minimal

En tant que Responsable planning,
je veux savoir précisément pourquoi aucun planning n'est possible,
afin de comprendre quoi changer sans chercher à l'aveugle.

**Acceptance Criteria:**

**Étant donné** le modèle CP-SAT
**Quand** il est construit
**Alors** chaque famille de contraintes appliquée à une entité (professeur, salle, groupe, verrou) est conditionnée par un littéral d'hypothèse nommé `(code_contrainte, entité)` (AD-8)

**Étant donné** une génération infaisable
**Quand** le solveur rend son noyau d'infaisabilité
**Alors** le noyau est réduit à un ensemble **minimal** par des résolutions successives, dans le budget de temps d'AD-7 : lever une seule de ses causes rend le problème faisable ou fait changer le diagnostic (FR15)
**Et** `domain/diagnosis` le traduit en causes `{code, params}` stockées dans le run

**Étant donné** l'exemple de UJ-2 (un groupe C1.1 alors qu'aucun professeur autorisé en C1 n'est disponible le mardi)
**Quand** j'ouvre l'onglet Diagnostic
**Alors** une seule carte affiche « Groupe C1.1, mardi 9 h–12 h : aucun professeur autorisé en C1 n'est disponible. », avec les éléments en cause en liens (groupe, séances, professeurs) (UX-DR31)
**Et** les codes C-1…C-8 n'apparaissent jamais seuls, au plus entre parenthèses ou dans l'infobulle « Règle » (UX-DR34)

**Étant donné** des affectations verrouillées qui rendent le problème impossible
**Quand** le diagnostic est produit
**Alors** la carte les désigne comme cause possible (FR22)

**Étant donné** un planning conforme généré précédemment
**Quand** le mois est infaisable
**Alors** le lien « Voir le dernier planning conforme » l'ouvre en lecture seule

**Étant donné** un jeu de cas infaisables de référence (niveau sans professeur, salles insuffisantes, seuil trop bas, verrou en conflit)
**Quand** la CI les génère
**Alors** chaque diagnostic est minimal et nomme la bonne cause

### Story 6.2 : Suivre une piste de solution et relancer

En tant que Responsable planning,
je veux que chaque cause me propose des solutions qui m'emmènent au bon endroit,
afin de lever le blocage en quelques clics.

**Acceptance Criteria:**

**Étant donné** une carte de diagnostic
**Quand** elle s'affiche
**Alors** elle propose au moins une piste produite par `domain/diagnosis`, seul générateur de pistes, par exemple « Autoriser le C1 pour un autre professeur », « Rendre un professeur disponible le mardi », « Retirer le groupe », « Relever le seuil de dépassement », « Libérer une salle » (FR16, AD-4)
**Et** aucune piste ne s'applique automatiquement

**Étant donné** la piste « Autoriser le C1 pour un autre professeur »
**Quand** je clique dessus
**Alors** un `Sheet` s'ouvre sur la liste des professeurs disponibles le mardi matin ; quand je choisis Claire, le contenu du même `Sheet` est remplacé par sa ligne, positionnée sur le sélecteur de niveaux, avec un bouton « Retour » (UX-DR10, UX-DR31)
**Et** j'enregistre C1 « autorisé » pour Claire, dans le mois concerné

**Étant donné** la modification enregistrée
**Quand** le `Sheet` se ferme
**Alors** la carte affiche « Modification faite. Relancer la génération. », et le bouton « Relancer la génération » est mis en avant

**Étant donné** la piste « Déverrouiller » d'une cause liée à un verrou
**Quand** je la valide
**Alors** le cas d'usage de déverrouillage retire le verrou en cause, et seulement lui (AD-6)

**Étant donné** la relance
**Quand** la génération réussit
**Alors** le bandeau affiche « 0 violation », et le groupe C1.1 a Claire comme professeure
**Et** si elle échoue encore, le diagnostic ne présente que les causes restantes

## Epic 7 : Ajuster à la main et remplacer

Le Responsable planning garde le dernier mot : il modifie un professeur ou une salle, avec un refus expliqué quand la règle l'interdit, verrouille et déverrouille, relance autour de ses choix, et remplace un professeur absent en validant lui-même le remplaçant (UJ-3).

### Story 7.1 : Changer le professeur d'une séance ou d'un groupe

En tant que Responsable planning,
je veux choisir moi-même le professeur d'une séance ou de tout un groupe,
afin de répondre à une demande de la direction sans casser les règles.

**Acceptance Criteria:**

**Étant donné** le tableau de planning
**Quand** je clique sur une cellule Professeur ou que j'appuie sur `Entrée`
**Alors** une `Combobox` s'ouvre ; les professeurs valides pour ce créneau viennent en premier, triés comme les remplaçants (niveau préféré, puis charge la plus faible) (UX-DR24)
**Et** les professeurs invalides sont grisés avec leur raison en clair, calculée par le serveur avec `domain/verifier` (« Non autorisé en B2 », « Absent ce jour », « Dépasserait le seuil de 2 h »), et ne peuvent pas être choisis (FR21, AD-4)

**Étant donné** le choix de Marc pour le groupe B1.1
**Quand** je prends la portée « toutes les séances du groupe sur la session »
**Alors** le cas d'usage vérifie, écrit et verrouille le professeur de chacune de ces séances, et seulement le professeur (AD-6)
**Et** la portée « cette séance » ne touche que la séance choisie

**Étant donné** une modification qui violerait une règle malgré tout (conflit détecté au moment de l'écriture)
**Quand** le serveur la reçoit
**Alors** il la refuse en `422` avec le code de la contrainte, et un Toast destructif l'explique en clair

**Étant donné** une modification appliquée
**Quand** je clique sur « Annuler » dans le Toast dans les 10 s
**Alors** le serveur restaure l'état précédent exact, verrou compris ; la restauration peut être refusée avec un code (AD-17)
**Et** le panneau de charge et le bandeau de conformité se mettent à jour

### Story 7.2 : Changer la salle d'un groupe

En tant que Responsable planning,
je veux choisir la salle d'un groupe,
afin de l'installer où je le souhaite pour toute la session.

**Acceptance Criteria:**

**Étant donné** une cellule Salle du tableau
**Quand** je l'ouvre
**Alors** la `Combobox` propose les salles libres en premier ; les salles occupées sont grisées avec le créneau en conflit (UX-DR24)
**Et** le message rappelle « La salle s'applique à toutes les séances du groupe B1.1. »

**Étant donné** le choix d'une salle
**Quand** je valide
**Alors** le cas d'usage écrit et verrouille `group_room_assignment` pour le groupe entier sur la session, indépendamment du professeur (C-8, AD-6)
**Et** les mêmes règles de refus et d'« Annuler » que la story 7.1 s'appliquent

### Story 7.3 : Gérer les verrous et relancer autour d'eux

En tant que Responsable planning,
je veux voir ce que j'ai verrouillé, le déverrouiller si besoin, et relancer le calcul en conservant mes choix,
afin de laisser l'outil optimiser le reste.

**Acceptance Criteria:**

**Étant donné** des champs verrouillés
**Quand** j'affiche le planning
**Alors** chaque cellule verrouillée porte un cadenas `locked`, annoncé « Affectation verrouillée » au lecteur d'écran (UX-DR25)
**Et** l'en-tête affiche « 20 professeurs verrouillés · 1 salle verrouillée », avec un filtre associé

**Étant donné** le cadenas d'une cellule Professeur
**Quand** je clique dessus
**Alors** il propose « Déverrouiller cette séance » ou « Déverrouiller le groupe » ; sur une cellule Salle, « Déverrouiller la salle du groupe »
**Et** le déverrouillage passe par le cas d'usage de la story 6.2

**Étant donné** des verrous
**Quand** je relance la génération et confirme
**Alors** les verrous sont fixés avant la résolution et conservés à l'identique ; seules les affectations non verrouillées changent (FR22, AD-8)
**Et** si les verrous rendent le problème impossible, le diagnostic les désigne (story 6.1)

### Story 7.4 : Remplacer un professeur absent

En tant que Responsable planning,
je veux qu'une absence saisie en cours de mois me propose des remplaçants, et choisir moi-même,
afin d'absorber l'imprévu sans refaire tout le planning.

**Acceptance Criteria:**

**Étant donné** un mois généré et une absence de Sophie sur deux jours saisie dans Professeurs du mois ou sur sa fiche (Établissement › Professeurs)
**Quand** l'absence touche des séances affectées
**Alors** aucune séance n'est désaffectée ; le vérificateur signale la violation C-2, et un bandeau affiche « 4 séances touchées. Proposer des remplaçants. » (FR7, AD-6, UX-DR21)
**Et** si l'absence est saisie dans le `Sheet` Absences de l'établissement, ce `Sheet` affiche « Mars 2027 : 4 séances touchées. Proposer des remplaçants. », dont le lien ouvre le Planning de ce mois avec le panneau Remplacement

**Étant donné** le lien du bandeau
**Quand** je clique dessus
**Alors** l'onglet Planning s'ouvre avec le panneau Remplacement non modal, à la place du panneau de charge (UX-DR30)
**Et** il affiche une section par séance touchée, avec les candidats libres, autorisés et dont la charge reste dans le seuil après remplacement, calculés par le serveur (FR19, AD-4)

**Étant donné** la liste des candidats
**Quand** elle s'affiche
**Alors** ceux qui ont ce niveau parmi leurs préférés viennent en premier, puis ceux dont la charge est la plus faible ; chacun montre sa charge avant et après le remplacement

**Étant donné** mon choix
**Quand** je clique sur « Appliquer le même remplaçant à toutes », puis sur « Valider les remplacements »
**Alors** les séances choisies reçoivent le remplaçant et sont verrouillées ; toutes les autres affectations restent inchangées ; rien ne s'applique sans cette validation (FR20, AD-6)
**Et** un Toast « Annuler » permet la restauration exacte pendant 10 s, et le bandeau revient à « 0 violation »

**Étant donné** une séance sans aucun candidat
**Quand** sa section s'affiche
**Alors** elle indique « Aucun remplaçant possible » et propose les pistes de `domain/diagnosis` (FR16), par exemple relever le seuil ou autoriser un niveau

**Étant donné** un mois déjà exporté
**Quand** le remplacement est validé
**Alors** la mention devient « Exporté le … · modifié depuis » (story 5.3), et je peux réexporter les PDF des professeurs concernés

## Epic 8 : Commercialiser

L'exploitant peut ouvrir le produit à d'autres Alliances en toute sécurité. Critères d'acceptation à détailler quand l'epic approchera. Hors de l'epic : inscription en libre-service et facturation, à décider plus tard.

### Story 8.1 : Rôles et gestion des membres

En tant qu'administrateur d'un établissement, je veux inviter, retirer et attribuer un rôle (administrateur, Responsable planning) aux comptes de mon établissement depuis l'application, afin de ne plus dépendre de la CLI de l'exploitant.

### Story 8.2 : Double authentification

En tant qu'utilisateur, je veux protéger mon compte par un second facteur (TOTP), afin qu'un mot de passe volé ne suffise pas.

### Story 8.3 : Mot de passe oublié par courriel

En tant qu'utilisateur, je veux réinitialiser mon mot de passe par un lien envoyé par courriel, afin de ne pas dépendre de l'exploitant.

### Story 8.4 : Journal d'audit des connexions

En tant qu'exploitant ou administrateur, je veux consulter les connexions réussies et échouées d'un établissement, afin de détecter un accès suspect.

### Story 8.5 : Exporter et effacer les données d'un établissement

En tant qu'exploitant, je veux exporter puis effacer toutes les données d'un seul établissement, afin de répondre à une demande RGPD ou à la fin d'un contrat sans toucher aux autres.
