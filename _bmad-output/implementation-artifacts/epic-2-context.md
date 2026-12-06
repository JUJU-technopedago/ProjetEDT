# Epic 2 Context: Décrire l'établissement

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Le Responsable planning décrit une fois pour toutes, dans les cinq onglets de la page Établissement (Réglages · Types de cours · Salles · Professeurs · Jours fériés), le cadre stable de son établissement : réglages, salles, types de cours et leurs horaires fixes, professeurs (niveaux, volume, indisponibilités récurrentes, absences datées) et jours fériés chargés depuis une source officielle. Ces données sont les **valeurs habituelles** que chaque nouveau mois recopiera ; seules les absences restent rattachées au professeur et sont lues par les mois. Sans elles, aucun mois ne peut être créé ni généré.

## Stories

- Story 2.1 : Régler l'établissement
- Story 2.2 : Gérer les salles
- Story 2.3 : Gérer les types de cours et leurs horaires
- Story 2.4 : Gérer les professeurs et leurs niveaux
- Story 2.5 : Saisir les indisponibilités récurrentes sur une grille
- Story 2.6 : Charger et corriger les jours fériés
- Story 2.7 : Saisir les congés et les absences d'un professeur

## Requirements & Constraints

- **Salles :** créer, modifier, supprimer (nom unique, non vide) ; suppression confirmée. L'avertissement « salle utilisée dans un planning » arrive plus tard, avec les affectations.
- **Types de cours :** nom, jours (lundi–samedi), heure de début, heure de fin, durée de session, volume par groupe. Une incohérence volume/horaires (« 60 h prévues, horaires : 57 h ») est un avertissement non bloquant ; fin ≤ début ou aucun jour coché est refusé.
- **Réglages :** nom, pays (pilote les jours fériés, indépendant de la langue), zone pour la France, logo PNG/SVG ≤ 1 Mo, seuil de dépassement entier 0–100 (0 par défaut).
- **Professeurs :** nom, niveaux autorisés et préférés (A1–C2 ; un préféré est toujours autorisé, le serveur refuse l'inverse), volume habituel par mois. Archivés, jamais supprimés ; anonymisables (le nom est remplacé, l'historique gardé). Aucun champ de coordonnées.
- **Indisponibilités récurrentes :** un professeur est **disponible par défaut** ; on saisit seulement les créneaux hebdomadaires où il ne peut pas enseigner. Sans indisponibilité : « Toujours disponible ».
- **Absences :** saisies à n'importe quelles dates, y compris sur plusieurs mois : « Un jour » (journée entière par défaut, ou plage horaire) ou « Une période » (journées entières par défaut, heure de départ le premier jour et heure de retour le dernier jour possibles). Une seule donnée, sans type ni motif : rien ne distingue un congé d'une indisponibilité ponctuelle (minimisation RGPD).
- **Jours fériés :** chargés automatiquement pour (pays, année), source et date de consultation affichées ; ajout, suppression et correction manuels qui priment toujours ; source injoignable signalée, saisie manuelle toujours possible.
- **Pas de saisie des horaires (décision de Julien, story à part après la 2.5) :** réglage d'établissement `time_step_minutes`, 30 min ou 1 h (30 par défaut), commun à la grille des indisponibilités et aux heures des absences.
- **Point ouvert (à trancher dans la spec de la 2.7) :** sort des absences qui se chevauchent (fusion, refus ou acceptation).

## Technical Decisions

- **Temps :** heure locale de l'établissement, sans fuseau. Dates ISO ; heures et durées en minutes entières (`540` = 9 h) ; jours ISO (1 = lundi), partout (base, API, domaine).
- **Format d'une absence :** intervalle semi-ouvert `[start_date start_minute, end_date end_minute)` ; journée entière = `0` à `1440`. Ex. « 3 au 14 mars, départ le 3 à 13 h, retour le 14 à 13 h » = `(2027-03-03, 780) → (2027-03-14, 780)`. Une fin qui ne suit pas le début est refusée par `ABSENCE_INVALIDE` avec `field`.
- **Tables (glossaire) :** `establishment`, `room`, `course_type`, `teacher` (`allowed_levels`, `preferred_levels`, `planned_minutes`), `weekly_unavailability` (liée au professeur), `absence` (liée au professeur par `teacher_id`, stockée une seule fois même si elle couvre plusieurs mois), `holiday_load`, `holiday_override`. Seuil : `overtime_threshold_pct`. Code en anglais selon le glossaire, textes utilisateur via le catalogue seulement.
- **Autonomie des mois :** à la création d'un mois, professeurs, indisponibilités récurrentes (vers `month_unavailability`), seuil, fériés effectifs et horaires des types de cours sont **copiés** ; l'établissement ne modifie jamais un mois existant. **Exception :** les absences ne sont pas copiées ; le mois lit celles qui recoupent ses dates. Ajouter ou modifier une absence change donc l'empreinte d'un mois déjà généré (voulu : avertissement et remplacement). Une absence ne désaffecte jamais une séance : le vérificateur signale la violation C-2 et le remplacement est proposé.
- **Jours fériés :** un adaptateur `HolidaySource` par source : France via `calendrier.api.gouv.fr/jours-feries/<zone>`, Japon via le CSV du Cabinet Office ; autres pays, et repli, via python-holidays (MIT, embarquée, jours nationaux ; dates islamiques estimées « à confirmer ») — Nager.Date abandonné le 2026-12-06. Chargement une fois par (établissement, pays, année) dans `holiday_load` ; corrections stockées à part, indexées par date, prioritaires ; liste effective par la seule fonction `effective(année)`. Adaptateurs testés sur des réponses enregistrées, sans réseau en CI.
- **Logo :** stocké en base SQLite ; un SVG est converti en PNG à l'envoi, seul le PNG est gardé.
- **Isolation :** toute table métier porte `establishment_id` non nul ; routes sous `/api/establishments/{id}/…`, `404 ETABLISSEMENT_INTROUVABLE` hors appartenance ; test d'isolation par ressource.
- **Erreurs et avertissements :** `{code, params}` (422 règle, 409 conflit), codes dans le registre, libellés dans `i18n/fr.json`.
- **SPA :** données serveur par TanStack Query seulement ; onglet ouvert dans l'URL ; « Annuler » d'un Toast = restauration serveur de l'état précédent exact ; tout calcul de règle (cohérence des horaires, validation) vit côté serveur. Schéma et migrations Alembic uniquement.

## UX & Interaction Patterns

- **Onglets d'état :** chaque onglet affiche une icône d'état (à faire, terminé, attention, bloquant) et un résumé, en texte accessible. Un établissement sans pays ouvre directement Réglages. « Créer un mois » reste désactivé tant qu'il manque une salle, un type de cours ou un professeur.
- **Tableaux de configuration (comme Excel) :** `Tab` cellule suivante, `Entrée` valide et ouvre une ligne vide, `Échap` annule ; enregistrement à la validation ou en quittant la ligne, « ✓ Enregistré », Toast « Annuler » 10 s ; ligne invalide gardée en édition avec l'erreur sous la cellule. Suppression par `AlertDialog`. Réglages : enregistrement explicite.
- **Sélecteur de niveaux :** six pastilles A1–C2 qui passent au clic de non autorisé (pointillés) à autorisé (contour sarcelle), puis préféré (fond plein + ★) ; flèches + `Espace` au clavier.
- **Tableau des professeurs :** colonne indisponibilités (« Toujours disponible » ou « Indisponible : mar. 9 h–12 h », « + N » au-delà de deux plages) avec bouton « Indisponibilités » ; colonne absences (la prochaine et leur nombre) avec bouton « Absences » ; archivage par le menu de ligne, case « Afficher les archivés », mention « (archivé) ».
- **Grille des indisponibilités (`Sheet`) :** lundi–samedi, 7 h–22 h, pas de 30 min ; cellule cochée = indisponible (`unavailability-cell-on`, gris foncé `#525252`), vide = disponible (fond blanc, bordure `#737373`) ; hachures réservées aux horaires des types de cours, comme repères. Glisser coche ou décoche selon la première cellule ; un clic agit sur une cellule ; « Copier le lundi sur toute la semaine », « Tout effacer » ; enregistrement explicite, confirmation si on ferme sans enregistrer. Clavier : flèches, `Espace`, `Maj`+flèches ; annonce « Mardi 9 h–9 h 30, indisponible ». La maquette `key-etablissement.html` est antérieure au changement et montre encore des disponibilités.
- **`Sheet` Absences :** liste (à venir d'abord, passées repliées) et « + Absence ». Formulaire (réutilisé par le mois en `Popover`) : « Un jour » ou « Une période », case « Journée entière » cochée par défaut ; décochée, heures de début et de fin (un jour), « Part à » ou « Revient à » (période). Dates non limitées, aucun champ motif. Puces : « mer. 10 mars · journée », « mer. 10 mars · 9 h–12 h », « 3–14 mars », « 3 mars 13 h – 14 mars » ; un clic sur une puce permet de modifier ou de supprimer.
- **Jours fériés :** sélecteur d'année, origine de chaque date (« Source officielle », « Ajouté à la main », « Corrigé »), « Source : …, consulté le … », « Recharger depuis la source » qui garde les corrections, bandeau Attention « Source indisponible (dernière consultation : …). La saisie manuelle reste possible. »
- **Règles transverses :** un seul `Sheet` à la fois, seul un `AlertDialog` peut s'ouvrir par-dessus ; une couleur ne porte jamais seule une information ; dates et heures formatées par `Intl` (« 9 h–12 h ») ; chiffres tabulaires ; WCAG 2.2 AA.

## Cross-Story Dependencies

- S'appuie sur l'epic 1 : établissement actif dans l'URL (`/e/{id}/…`), coquille, catalogue, client d'API généré. Les stories 2.1 à 2.3 sont terminées.
- 2.1 fournit la page à onglets et le pays/zone dont dépend 2.6. 2.2 et 2.3 posent le comportement des tableaux de configuration, réutilisé par 2.4.
- 2.5 et 2.7 dépendent de 2.4 (ligne professeur, boutons « Indisponibilités » et « Absences ») ; 2.5 affiche les horaires de 2.3 en hachures.
- Epic 3 : la création du mois copie ces valeurs habituelles (`month_unavailability`, sans les absences) ; la story 3.4 réutilise le formulaire d'absence de la 2.7 et écrit dans la même table `absence`.
- Epics 4 et 7 : une absence ajoutée après génération rend le mois « modifié depuis » (4.5) et, saisie dans le `Sheet` Absences sur un mois généré, affiche « Mars 2027 : N séances touchées. Proposer des remplaçants. » vers le remplacement (7.4). Le libellé de ce lien relève de la 7.4.
