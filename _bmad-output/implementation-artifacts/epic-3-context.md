# Epic 3 Context: Préparer un mois

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Le Responsable planning crée un mois de planification autonome (un mois civil) à partir des valeurs habituelles de l'établissement, y place ses sessions et ses groupes (repris du mois précédent ou ajoutés en un clic, déjà nommés), ajuste pour ce mois seulement le volume et les indisponibilités des professeurs, voit et ajoute leurs absences, puis voit les séances qu'un jour férié retire et choisit leur rattrapage. À la fin de l'epic, le mois est prêt à être généré (epic 4). Un mois créé ne bouge plus quand l'établissement change : c'est ce qui protège les mois passés et exportés.

## Stories

- Story 3.1 : Créer un mois et ses sessions
- Story 3.2 : Composer les groupes avec des noms automatiques
- Story 3.3 : Ajuster les professeurs pour le mois
- Story 3.4 : Voir et ajouter les absences dans le mois
- Story 3.5 : Calculer les séances et voir celles qu'un férié retire
- Story 3.6 : Choisir le mode de rattrapage
- Story 3.7 : Décaler un férié au dernier moment dans un mois créé
- Story 3.8 : Ajouter ou retirer une session, supprimer un mois en préparation (ajoutée le 2026-12-11, décision 4B)

## Requirements & Constraints

- **Mois :** un par mois civil (`AAAA-MM`) et par établissement ; un mois existant ne peut pas être recréé. « Créer un mois » reste désactivé, raison affichée, sans au moins une salle, un type de cours et un professeur actif.
- **Session :** un type de cours + une date de début (par défaut le premier jour prévu par ses horaires dans le mois) ; la fin se déduit de la durée de session. Une session et ses rattrapages restent dans le mois (`SESSION_HORS_MOIS`). Nom affiché : « Intensif matin · mars 2027 ».
- **Fériés non chargés :** création refusée si l'année n'a jamais été chargée (`JOURS_FERIES_NON_CHARGES`), sauf confirmation explicite d'une saisie manuelle.
- **Groupes :** nom + niveau (A1–C2, pas de sous-niveaux) ; nom unique dans le mois ; nom automatique « niveau.numéro », numéroté par niveau sur tout le mois, toutes sessions confondues (A1.3 si A1.1 et A1.2 existent). Le niveau, pas le nom, compte pour les autorisations.
- **Reprise du mois précédent :** copie les groupes (nom, niveau, type de cours) dans les sessions correspondantes, jamais leurs affectations.
- **Professeurs du mois :** présence (« Ce mois-ci » désactivé = non proposé ce mois), volume, indisponibilités propres au mois. « Reprendre l'habituel » recopie la valeur actuelle de l'établissement, ligne par ligne.
- **Heures disponibles** (calculées par le serveur) : créneaux des types de cours des sessions du mois, moins indisponibilités récurrentes, fériés et absences. Inférieures au volume → ligne et onglet en Attention, sans bloquer.
- **Absences :** jamais limitées au mois à la saisie ; affichées entières dans la puce, tronquées aux dates du mois pour le calcul ; aucun motif (RGPD).
- **Séances :** déduites des horaires figés de la session, hors fériés ; les séances retirées sont listées par groupe avec les heures perdues.
- **Rattrapage :** aucun mode par défaut ; un groupe touché sans mode bloque la génération. « En fin de session » : une séance au prochain jour prévu après la dernière séance, dans le mois, sinon heures manquantes. « Par allongement » : heures perdues réparties sur les autres séances de la session, 30 min au plus par séance (C-7), d'abord dans la même semaine. Heures manquantes = avertissement non bloquant, chiffré (« 1 h 30 manquante »).
- **Jours travaillés exceptionnels** tombés un jour sans cours habituel : n'ajoutent aucune séance d'office ; proposés comme dates candidates de rattrapage, au choix du Responsable, mois par mois. Un jour travaillé qui a déjà des cours habituels les garde.
- **Conditions bloquantes de la génération :** aucune session, une session sans groupe, un groupe touché par un férié sans mode de rattrapage.

## Technical Decisions

- **Mois autonome (AD-18) :** la création copie, en une seule transaction, dans les tables du mois : professeurs actifs (`month_teacher` : présence, niveaux autorisés/préférés, volume ; `month_unavailability`), seuil, fériés et jours travaillés exceptionnels effectifs des dates du mois (`month_holiday`), et pour chaque session les horaires de son type de cours (jours, heures, volume, durée). Archivés non copiés. Vérificateur, solveur, charge et empreinte ne liront que ces tables. Modifier l'établissement ne touche jamais un mois existant.
- **Absences (exception AD-18) :** pas copiées ; rattachées au professeur (`absence.teacher_id`) ; le mois lit celles qui recoupent ses dates. Intervalle semi-ouvert `[start_date start_minute, end_date end_minute)`.
- **Séances (AD-11) :** pas de table ; `domain/lessons` les calcule par une fonction pure (horaires figés de la session, fériés du mois, choix de rattrapage), clé `(group_id, date, start_minute)`. Rattrapages déterminés avant toute résolution ; l'allongement ne change que l'heure de fin. Répartition des allongements déterministe, définie une seule fois dans `domain/lessons` (formule à décider dans la story 3.6), testée. Tests unitaires : fériés, bornes de session, mois de 28 à 31 jours.
- **Avertissements :** séance retirée, heures manquantes, heures disponibles insuffisantes sont des `{code, params}` recalculés à chaque lecture, jamais des violations.
- **Tables (glossaire) :** `planning_month`, `session`, `class_group`, `month_teacher`, `month_unavailability`, `month_holiday`, `makeup_choice` (`end_of_session` / `extension`). Toutes portent `establishment_id` non nul ; routes sous `/api/establishments/{id}/…`, test d'isolation par ressource (AD-19).
- **Statut du mois :** calculé par le serveur seul et renvoyé à la SPA (ici « En préparation »), jamais stocké.
- **Capacités :** mois, sessions, groupes, professeurs du mois et lecture des absences dans `application/months` ; séances et rattrapages dans `domain/lessons` ; SPA dans `features/months`.
- **Conventions reprises :** temps en minutes entières et dates ISO (AD-10), codes `{code, params}` + `i18n/fr.json` (AD-9), erreurs 422, TanStack Query et onglet dans l'URL, « Annuler » = restauration serveur (AD-17), migrations Alembic seules (AD-14).

## UX & Interaction Patterns

- **Liste des mois :** chaque mois avec son statut en pilule ; état vide « Aucun mois de planification. Créer un mois. ».
- **Dialogue Créer un mois :** choix du mois (existants grisés « Déjà créé »), une case par type de cours avec date de début et fin en lecture seule, « Reprendre les groupes du mois précédent » cochée par défaut quand ce mois existe.
- **Page d'un mois :** en-tête (nom, statut, « Générer le planning » visible depuis tous les onglets, désactivé avec la raison et un lien vers l'onglet à compléter) ; onglets Groupes · Professeurs du mois · Fériés et rattrapages · Planning, dans l'URL ; « Groupes » par défaut tant que le mois n'est pas généré. Chaque onglet porte une icône d'état (à faire, terminé, attention, bloquant) et un résumé (« 2 sessions · 9 groupes ») en texte accessible ; ordre de remplissage libre.
- **Groupes :** un tableau par session, modifiable comme Excel (`Tab`, `Entrée`, `Échap`, « ✓ Enregistré », Toast « Annuler » 10 s) ; rangée « + A1 » … « + C2 » ; suppression par `AlertDialog`.
- **Professeurs du mois :** un seul tableau ; marque « modifié pour ce mois » avec « Habituel : 32 h · Reprendre l'habituel » ; « Indisponibilités » ouvre la grille de la story 2.5 dans un `Sheet`, avec la case « Enregistrer aussi comme indisponibilités habituelles » décochée par défaut ; Attention « 32 h disponibles pour 40 h prévues ».
- **Absences dans le mois :** puces (« mer. 10 mars · journée », « 28 févr. – 3 mars ») ; « + Absence » ouvre le formulaire de la story 2.7 en `Popover` sur la ligne ; clic sur une puce pour modifier ou supprimer.
- **Fériés et rattrapages :** « Jeudi 18 mars : férié · 9 séances retirées », puis une ligne par groupe touché (séances retirées, heures perdues, choix segmenté « En fin de session / Par allongement », résultat en direct « Rattrapé en totalité » / « 1 h 30 manquante », badge Attention si manquant) ; « Appliquer à tous les groupes touchés » ; rappel des fériés du mois en lecture seule ; mois sans férié → rien à rattraper, onglet terminé ; un groupe ajouté plus tard et touché remet l'onglet à « à faire ».
- Au plus un `Sheet` à la fois ; chaque état combine couleur, icône et libellé ; WCAG 2.2 AA.

## Cross-Story Dependencies

- Repose sur l'epic 2 : valeurs habituelles (professeurs, indisponibilités, seuil, types de cours et horaires, fériés effectifs via `effective(année)`, jours travaillés exceptionnels de la 2.10), grille des indisponibilités (2.5), formulaire d'absence (2.7) avec le champ de date réglé (2.11).
- 3.1 d'abord (mois, sessions, copie) ; la reprise des groupes du dialogue relève de 3.2 ; 3.4 prolonge 3.3 (même tableau, heures disponibles) ; 3.6 dépend de 3.5 ; 3.7 suppose 3.5–3.6 ; 3.8 repose sur 3.1 et 3.2 (nombre de groupes retirés).
- Vers l'epic 4 : le solveur et le vérificateur lisent les tables du mois et les séances de `domain/lessons` ; la story 4.5 ajoute la suppression d'un groupe déjà planifié (nombre de séances, suppression explicite des affectations) et le suivi des données modifiées.
- Vers l'epic 7 : une absence ajoutée dans un mois déjà généré déclenche le remplacement (story 7.4) ; le déplacement des séances d'un férié décalé dans un mois généré (3.7) y est proposé.
