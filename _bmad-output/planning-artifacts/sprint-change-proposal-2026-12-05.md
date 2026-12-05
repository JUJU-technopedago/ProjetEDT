---
title: "Sprint Change Proposal — indisponibilités des professeurs"
date: 2026-12-05
status: approved
scope: moderate
trigger: "préparation de la story 2.4 (Gérer les professeurs et leurs niveaux), demande de Julien"
---

# Sprint Change Proposal : indisponibilités des professeurs

## 1. Résumé du problème

En préparant la story 2.4, Julien demande trois façons de dire qu'un professeur ne peut pas enseigner :

- **les indisponibilités récurrentes**, par exemple tous les mardis matin ;
- **les indisponibilités ponctuelles**, sur un jour : journée entière par défaut, ou plage horaire ;
- **les périodes de congés**, sur plusieurs jours. Les bornes sont des journées entières par défaut, mais un professeur peut partir ou revenir à 13:00. Dans ce cas, l'interface demande l'heure de départ ou de retour.

Le plan actuel ne le permet pas :

- **FR-6 / story 2.5 :** on dessine les créneaux où le professeur **est disponible**. Tout le reste est une indisponibilité. Il n'existe donc pas de « disponible par défaut, sauf le mardi matin ».
- **FR-7 / story 3.4 :** une absence se saisit **dans un mois de planification**, et elle est limitée à ce mois. Des congés à cheval sur deux mois, ou saisis longtemps à l'avance, n'ont pas leur place.

**Type :** nouvelle exigence du métier.

## 2. Décisions de Julien (2026-12-05)

1. **Grille inversée :** un professeur est disponible par défaut. La grille de la semaine de la story 2.5 garde son interaction, mais on y dessine les **indisponibilités récurrentes**.
2. **Absences sur la fiche du professeur :** les congés et les indisponibilités ponctuelles se saisissent sur la fiche du professeur, à n'importe quelles dates, y compris à cheval sur plusieurs mois. Une nouvelle story de l'epic 2 porte cette saisie. La story 3.4 affiche ces absences dans le mois et permet d'en ajouter.
3. **Aucun type stocké :** une seule donnée, l'**absence**, avec une date et une heure de début et une date et une heure de fin. L'interface propose « Un jour » ou « Une période ». Comme rien ne distingue un congé d'une indisponibilité ponctuelle, aucun motif n'est enregistré et NFR10 reste respectée.

## 3. Analyse d'impact (checklist)

| # | Point | Statut | Constat |
|---|---|---|---|
| 1.1 | Story déclencheuse | [x] | 2.4, avant toute implémentation des professeurs |
| 1.2 | Problème | [x] | Nouvelle exigence : disponible par défaut, indisponibilités récurrentes et absences datées libres |
| 1.3 | Preuves | [x] | FR-6, FR-7, stories 2.5 et 3.4, AD-18, diagramme ER (`AVAILABILITY`, `ABSENCE` rattachée à `MONTH_TEACHER`) |
| 2.1 | Epic 2 | [!] | Réalisable avec deux changements : la 2.5 est inversée et une story 2.7 est ajoutée. La 2.4 ne change pas |
| 2.2 | Changements d'epic | [!] | Epic 2 : FR7 (saisie) ajoutée à sa couverture. Epic 3 : la 3.3 et la 3.4 sont amendées |
| 2.3 | Epics suivants | [!] | Epic 4 : C-2 est reformulée sans changer d'effet. Epic 6 : le libellé d'une piste change. Epic 7 : la 7.4 est déclenchée aussi par une absence saisie dans l'établissement |
| 2.4 | Epics obsolètes ou nouveaux | [N/A] | Aucun |
| 2.5 | Ordre | [x] | La 2.7 ne dépend que de la 2.4 ; elle se place en fin d'epic 2, sans renumérotation |
| 3.1 | PRD | [!] | Glossaire §3, FR-6, FR-7, C-2, une piste de FR-16, table §9. Le MVP est inchangé |
| 3.2 | Architecture | [!] | AD-10 (format d'une absence), AD-18 (exception pour les absences), diagramme ER, glossaire, carte des capacités, données personnelles |
| 3.3 | UX | [!] | Grille inversée (DESIGN et EXPERIENCE), nouveau `Sheet` Absences dans Établissement › Professeurs, saisie d'absence sans limite au mois, parcours UJ |
| 3.4 | Autres artefacts | [N/A] | Aucun code n'existe pour les professeurs : pas de migration, pas de CI ni de déploiement touchés |
| 4.1 | Ajustement direct | Viable | Effort moyen (une story de plus, trois stories amendées), risque faible |
| 4.2 | Retour arrière | Non viable | Rien à défaire |
| 4.3 | Revue du MVP | Non nécessaire | Aucune exigence retirée |

## 4. Approche retenue

**Ajustement direct.** Le changement arrive avant toute table des professeurs : aucune donnée n'est à migrer.

- **Effort :** moyen. La story 2.7 s'ajoute. La 2.5 reste de taille égale, car seul le sens de la grille change. La 3.4 devient plus simple : elle réutilise le formulaire de la 2.7.
- **Risque :** faible. Un point d'architecture est à acter (§5.2, AD-18) : les absences ne sont pas copiées dans le mois.
- **Délai :** une story de plus dans l'epic 2.

## 5. Modifications détaillées

### 5.1 PRD (`prds/prd-emploi-du-temps-2026-11-29/prd.md`)

- **§3, Professeur :** « …ses niveaux préférés, ses disponibilités et son volume horaire prévu. » → « …ses niveaux préférés, ses indisponibilités et son volume horaire prévu. »
- **§3, Disponibilité :** l'entrée est remplacée par :
  - **Indisponibilité récurrente :** créneau hebdomadaire où un professeur ne peut pas enseigner, par exemple tous les mardis de 9 h à 12 h. En dehors de ses indisponibilités et de ses absences, un professeur est **disponible**.
- **§3, Absence :** « indisponibilité ponctuelle et datée d'un professeur. » → « indisponibilité datée d'un professeur, à n'importe quelles dates. Elle porte sur **un jour** (journée entière par défaut, ou plage horaire) ou sur **une période** de plusieurs jours, par exemple des congés. Une période couvre des journées entières par défaut ; le premier jour peut commencer à une heure donnée (départ à 13 h) et le dernier jour peut finir à une heure donnée (retour à 13 h). L'outil ne distingue pas un congé d'une indisponibilité ponctuelle. »
- **FR-6 :** « Saisir les disponibilités récurrentes. Le Responsable planning peut définir, pour chaque professeur, ses créneaux hebdomadaires de disponibilité. » → « **Saisir les indisponibilités récurrentes.** Le Responsable planning peut définir, pour chaque professeur, ses créneaux hebdomadaires d'indisponibilité. Sans indisponibilité, un professeur est disponible sur tous les créneaux. »
- **FR-7 :** « Le Responsable planning peut saisir une absence datée pour un professeur, sur une journée entière ou une plage horaire. » → « Le Responsable planning peut saisir une absence pour un professeur, à tout moment et à n'importe quelles dates : un jour (journée entière par défaut, ou plage horaire) ou une période (journées entières par défaut, heure de départ le premier jour et heure de retour le dernier jour possibles). » La phrase sur le remplacement est conservée, avec cette précision : « …qu'elle soit saisie sur la fiche du professeur ou dans le mois. »
- **C-2 :** « …n'est jamais affecté hors de ses disponibilités, ni pendant une absence. » → « …n'est jamais affecté pendant une indisponibilité récurrente, ni pendant une absence. »
- **FR-16, exemples de pistes :** « ajouter une disponibilité » → « retirer une indisponibilité ».
- **§9, table :** « Les disponibilités se saisissent sur une grille de la semaine » → « Les indisponibilités récurrentes se saisissent sur une grille de la semaine ».
- **NFR10 et §6 RGPD :** pas de changement. Aucun motif n'est stocké.

### 5.2 Architecture (`architecture/…/ARCHITECTURE-SPINE.md`)

- **AD-10, format :** une absence est un intervalle semi-ouvert `[start_date start_minute, end_date end_minute)`, en minutes entières depuis minuit et en heure locale de l'établissement. Une journée entière va de `0` à `1440`. Par exemple, « du 3 au 14 mars, départ le 3 à 13 h » s'écrit `(2027-03-03, 780) → (2027-03-14, 1440)`. Une absence dont la fin ne suit pas le début est refusée (`ABSENCE_INVALIDE`, avec `field`).
- **AD-18, amendée :**
  - **Copie à la création d'un mois :** « disponibilités » → « indisponibilités récurrentes » (`month_unavailability`).
  - **Nouvelle exception, pour les absences :** les absences ne sont **pas copiées** dans le mois. Ce sont des faits datés, rattachés au professeur (`absence.teacher_id`). Le mois lit celles qui recoupent ses dates : vérificateur, solveur, charge, heures disponibles et empreinte. La photographie du solveur (AD-7) les fige au lancement. Ajouter une absence change donc l'empreinte d'un mois déjà généré : c'est voulu, puisque cela déclenche FR-19 et la story 4.5.
- **AD-6, Absence :** pas de changement de règle. La phrase « une absence saisie après la génération ne désaffecte jamais » vaut aussi pour une absence saisie dans l'établissement.
- **Diagramme ER :**
  - `TEACHER ||--o{ AVAILABILITY : "habituelle"` devient `TEACHER ||--o{ WEEKLY_UNAVAILABILITY : "habituelle"`.
  - `MONTH_TEACHER ||--o{ MONTH_AVAILABILITY : a` devient `MONTH_TEACHER ||--o{ MONTH_UNAVAILABILITY : a`.
  - `MONTH_TEACHER ||--o{ ABSENCE : a` devient `TEACHER ||--o{ ABSENCE : a`.
- **Glossaire FR → code :** « Disponibilité `availability` » → « Indisponibilité récurrente `weekly_unavailability` ». « Absence `absence` » ne change pas.
- **Données personnelles :** « disponibilités, volume, absences (dates et plages seulement) » → « indisponibilités récurrentes, volume, absences (dates et heures seulement) ».
- **Carte des capacités :** FR-7 (saisie) rejoint la ligne « FR-1… FR-6 (établissement, valeurs habituelles) ». FR-7 (lecture dans le mois) reste avec `application/months`.

### 5.3 UX (`ux-designs/ux-emploi-du-temps-2026-11-29/`)

- **DESIGN.md, grille :** « Une cellule cochée prend `availability-cell-on` (primaire) » → les jetons sont renommés `unavailability-cell-on` et `unavailability-cell-off`.
  - Une cellule cochée est **indisponible** : fond neutre foncé (`{colors.foreground}` à 70 %).
  - Une cellule vide est disponible : fond blanc, bordure `#737373` inchangée.
  - Les hachures restent réservées aux horaires des types de cours, affichés comme repères.
  - Le texte qui associe la sarcelle aux « cases de disponibilité cochées » est retiré.
- **EXPERIENCE.md, surfaces :**
  - Le « Sheet Disponibilités » devient le « Sheet Indisponibilités », avec la même grille.
  - **Nouveau `Sheet` Absences :** il s'ouvre par le bouton « Absences » d'une ligne de Établissement › Professeurs. Il présente la liste des absences, les absences à venir en premier et les absences passées repliées, puis le bouton « + Absence ».
- **Saisie d'absence**, la même dans le `Sheet` Absences et dans Professeurs du mois :
  - Le choix « Un jour » ou « Une période » est proposé.
  - **Un jour :** une date, et la case « Journée entière » cochée par défaut. Décochée, elle laisse saisir une heure de début et une heure de fin.
  - **Une période :** une date de début et une date de fin, chacune avec sa case « Journée entière » cochée par défaut. Décochée sur la date de début, elle affiche « Part à » (heure). Décochée sur la date de fin, elle affiche « Revient à » (heure).
  - Les dates ne sont pas limitées. Il n'y a aucun champ motif.
  - **Puces :** « mer. 10 mars · journée », « mer. 10 mars · 9 h–12 h », « 3–14 mars », « 3 mars 13 h – 14 mars ».
- **Tableau des professeurs :** la colonne « Disponibilités » affiche « Toujours disponible », ou bien « Indisponible : mar. 9 h–12 h » (au-delà de deux plages, « + N »). La colonne « Absences » affiche la prochaine absence et leur nombre.
- **Clavier :** l'annonce d'une cellule devient « Mardi 9 h–9 h 30, indisponible » ou « …, disponible ».
- **Parcours :** UJ-1 étape 4 (« décale dans la grille les disponibilités de Julie ») → « …les indisponibilités de Julie ». Premier lancement, étape 5 → « …puis ses indisponibilités récurrentes sur la grille et ses absences ».

### 5.4 Epics (`epics.md`)

**Inventaire des exigences**

- **FR6 :** « …ses créneaux hebdomadaires de disponibilité… » → « …ses créneaux hebdomadaires d'indisponibilité, sur une grille de la semaine ; sans indisponibilité, il est disponible. »
- **FR7 :** « …saisit une absence datée (journée entière ou plage horaire)… » → « …saisit une absence à n'importe quelles dates : un jour (journée entière par défaut ou plage horaire) ou une période (journées entières par défaut, heure de départ et de retour possibles aux bornes)… ».
- **FR12 :** « disponibilités et absences » → « indisponibilités et absences ».
- **AD-18 :** le résumé est aligné sur §5.2.
- **UX-DR13 :** « résumé des disponibilités habituelles avec bouton « Disponibilités » » → « résumé des indisponibilités récurrentes avec bouton « Indisponibilités », résumé des absences avec bouton « Absences » ».
- **UX-DR15 :** « Grille de disponibilités… annonce « Mardi 9 h–9 h 30, disponible » » → « Grille des indisponibilités récurrentes (cellule cochée = indisponible)… case « Enregistrer aussi comme indisponibilités habituelles »… annonce « Mardi 9 h–9 h 30, indisponible » ».
- **UX-DR20 :** « disponibilités du mois » → « indisponibilités du mois » ; « absences (puces + « + Absence ») » ne change pas.
- **UX-DR21 :** « date ou plage, journée entière ou plage horaire » → « « Un jour » ou « Une période », journée entière par défaut, heures aux bornes si décochée, dates non limitées au mois ».
- **Couverture :**
  - FR6 → « Epic 2 - Indisponibilités récurrentes (grille) ».
  - FR7 → « Epic 2 (saisie sur la fiche du professeur), Epic 3 (affichage et ajout dans le mois), Epic 7 (remplacement déclenché) ».
  - « FRs covered » de l'epic 2 : FR7 (saisie) est ajouté.

**Story 2.4 : pas de changement.** Ses critères ne touchent ni les disponibilités ni les absences.

**Story 2.5 : « Saisir les indisponibilités récurrentes sur une grille »**

```
En tant que Responsable planning,
je veux dessiner les indisponibilités récurrentes d'un professeur sur une grille de la semaine,
afin de dire en quelques gestes quand il ne peut jamais enseigner.

Étant donné un professeur sans indisponibilité
Quand je regarde sa ligne
Alors elle affiche « Toujours disponible »

Étant donné la ligne d'un professeur
Quand je clique sur « Indisponibilités »
Alors un Sheet s'ouvre avec une grille du lundi au samedi, de 7 h à 22 h, par tranches de 30 minutes (UX-DR15, FR6)
Et les horaires des types de cours existants s'affichent en hachures comme repères

Étant donné la grille
Quand je fais glisser la souris depuis une cellule vide
Alors toutes les cellules parcourues deviennent indisponibles ; depuis une cellule indisponible, elles redeviennent disponibles ; un clic n'agit que sur une cellule
Et « Copier le lundi sur toute la semaine » et « Tout effacer » fonctionnent

Étant donné des modifications non enregistrées
Quand je ferme le Sheet
Alors une confirmation me prévient
Et « Enregistrer » stocke les créneaux dans `weekly_unavailability` (minutes entières, jours ISO) et met à jour le résumé de la ligne (« Indisponible : mar. 9 h–12 h »)

Étant donné l'usage au clavier
Quand je parcours la grille
Alors les flèches déplacent la cellule active, `Espace` coche, `Maj`+flèches étend la sélection, et chaque cellule est annoncée sous la forme « Mardi 9 h–9 h 30, indisponible » (UX-DR36)
```

**Nouvelle story 2.7 : « Saisir les congés et les absences d'un professeur »**

```
En tant que Responsable planning,
je veux noter à l'avance les congés et les absences ponctuelles d'un professeur, à n'importe quelles dates,
afin que l'outil ne lui attribue aucune séance à ces moments-là, quel que soit le mois.

Étant donné la ligne de Sophie dans Établissement › Professeurs
Quand je clique sur « Absences »
Alors un Sheet affiche ses absences (à venir d'abord, passées repliées) et un bouton « + Absence » (UX-DR13, UX-DR21)
Et il n'existe aucun champ motif (NFR10)

Étant donné « + Absence » et le choix « Un jour »
Quand je choisis le mercredi 10 mars sans rien changer d'autre
Alors l'absence couvre la journée entière (0 → 1440) et s'affiche « mer. 10 mars · journée »
Et si je décoche « Journée entière », je saisis une heure de début et une heure de fin (« mer. 10 mars · 9 h–12 h »)

Étant donné le choix « Une période » du 3 au 14 mars
Quand je valide sans rien changer d'autre
Alors l'absence couvre les journées entières du 3 au 14 mars (« 3–14 mars »)
Et si je décoche « Journée entière » sur le 3 mars, l'outil me demande l'heure de départ (« Part à 13:00 ») ; sur le 14 mars, l'heure de retour (« Revient à 13:00 ») ; l'absence est stockée (2027-03-03, 780) → (2027-03-14, 780) (AD-10)

Étant donné une période qui commence en mars et finit en avril
Quand je l'enregistre
Alors elle est acceptée et stockée une seule fois dans `absence`, rattachée au professeur (AD-18)

Étant donné une fin qui ne suit pas le début (même jour, retour avant le départ)
Quand je valide
Alors l'absence est refusée avec un code et l'erreur sous le champ concerné

Étant donné une absence
Quand je clique sur sa puce
Alors je peux la modifier ou la supprimer (suppression avec AlertDialog, « Annuler » dans le Toast)
```

**Story 3.1, création du mois :** « …(présence, niveaux autorisés et préférés, volume, disponibilités)… » → « …(présence, niveaux autorisés et préférés, volume, indisponibilités récurrentes)… ; les absences ne sont pas copiées (AD-18) ».

**Story 3.3 :**
- « ajuster le volume et les disponibilités » → « ajuster le volume et les indisponibilités récurrentes ».
- « résumé des disponibilités du mois avec le bouton « Disponibilités » » → « résumé des indisponibilités du mois avec le bouton « Indisponibilités » ».
- « `month_availability` » → « `month_unavailability` ».
- « Enregistrer aussi comme disponibilités habituelles » → « Enregistrer aussi comme indisponibilités habituelles ».
- **Heures disponibles :** « elle donne les heures disponibles sur le mois, jours fériés et absences déduits » → « elle donne les heures du mois où le professeur pourrait enseigner : les créneaux des types de cours des sessions du mois, moins ses indisponibilités récurrentes, les jours fériés et ses absences ». Comme un professeur est disponible par défaut, ce calcul doit se faire sur les horaires de cours, et non sur la journée entière.

**Story 3.4 : « Voir et ajouter les absences dans le mois »**

```
En tant que Responsable planning,
je veux voir dans le mois les absences de chaque professeur et pouvoir en ajouter sans quitter le mois,
afin que l'outil ne lui attribue aucune séance à ces moments-là.

Étant donné la ligne de Sophie dans Professeurs du mois
Quand des absences saisies sur sa fiche recoupent le mois
Alors elles s'affichent en puces, tronquées aux dates du mois pour le calcul, entières dans la puce (« 28 févr. – 3 mars »)

Étant donné « + Absence » sur la ligne
Quand je l'utilise
Alors le même formulaire que la story 2.7 s'ouvre en Popover (UX-DR21), avec des dates non limitées au mois
Et l'absence est enregistrée sur la fiche du professeur (même table `absence`) ; elle apparaît aussi dans Établissement › Professeurs

Étant donné une absence enregistrée le mercredi 10 mars, journée entière
Quand le Popover se ferme
Alors les heures disponibles de Sophie diminuent en conséquence

Étant donné une absence
Quand je clique sur sa puce
Alors je peux la modifier ou la supprimer
Et le remplacement qu'elle déclenche dans un mois déjà généré relève de la story 7.4
```

**Story 4.5 :** « (disponibilité, absence, groupe…) » → « (indisponibilité, absence, groupe…) ». Une absence saisie dans l'établissement qui recoupe le mois compte comme une modification du mois.

**Story 6.2 :** la piste « Rendre un professeur disponible le mardi » ne change pas. Son action ouvre la grille des indisponibilités pour retirer le créneau.

**Story 7.4 :** « une absence de Sophie sur deux jours saisie dans Professeurs du mois » → « …saisie dans Professeurs du mois ou sur sa fiche (Établissement › Professeurs) ». Nouveau critère : quand l'absence est saisie dans le `Sheet` Absences et touche un mois déjà généré, le `Sheet` affiche « Mars 2027 : 4 séances touchées. Proposer des remplaçants. », qui ouvre le Planning de ce mois avec le panneau Remplacement.

## 6. Transmission

**Portée :** modérée, avec une réorganisation du backlog.

- **Développeur (ce projet) :**
  - appliquer les modifications 5.1 à 5.4 aux documents ;
  - recompiler `epic-2-context.md` ;
  - ajouter `2-7-saisir-les-congés-et-les-absences-d-un-professeur: backlog` dans `sprint-status.yaml` ;
  - renommer la clé de la 2.5 en `2-5-saisir-les-indisponibilités-récurrentes-sur-une-grille` ;
  - dans Kaneo, créer la sous-tâche 2.7 sous l'epic 2 et mettre à jour les descriptions des tâches 2.5, 3.3, 3.4 et 7.4 ;
  - faire un commit `docs(planning): …`.
- **Points laissés à la spec de la 2.7 :**
  - Les absences qui se chevauchent sont-elles fusionnées, refusées ou acceptées telles quelles ?
  - Quel pas pour les heures : 5 min, ou 30 min comme la grille ?
- **Critères de réussite :**
  - plus aucune mention de « disponibilités » saisies comme créneaux positifs dans le PRD, les epics, l'architecture et l'UX ;
  - FR6 et FR7 couverts par des stories ;
  - la 2.4 se lance sans changement de son contenu.
