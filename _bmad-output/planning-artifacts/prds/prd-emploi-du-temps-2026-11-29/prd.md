---
title: "PRD — emploi du temps"
status: final
created: 2026-11-29
updated: 2026-12-01
---

# PRD : emploi du temps
*Titre de travail, à confirmer.*

## 0. Objet du document

Ce PRD décrit les exigences de la V1 d'**emploi du temps**, l'application web qui génère l'emploi du temps d'une Alliance française. Il s'adresse au porteur du produit et aux étapes BMAD suivantes : UX, architecture, epics et stories. Il s'appuie sur le brief finalisé et ne le répète pas : `_bmad-output/planning-artifacts/briefs/brief-emploi-du-temps-2026-11-29/brief.md`.

Les termes du **Glossaire (§3)** s'emploient tels quels dans tout le document. Les exigences fonctionnelles (FR) sont numérotées en continu. Les règles strictes ont leur propre numérotation (C-n), et les hypothèses sont marquées `[HYPOTHÈSE]`, puis récapitulées en §11. Les choix techniques figurent dans `addendum.md`.

## 1. Vision

Aujourd'hui, l'emploi du temps de l'Alliance se construit à la main sur Excel. Cela prend environ 5 heures par session, et aucune garantie n'empêche les erreurs : professeur en double, professeur pendant une absence, salle occupée deux fois.

**Emploi du temps** fait de ce casse-tête un calcul. Le Responsable planning décrit une fois son établissement, ses professeurs et ses types de cours. À chaque session, l'outil affecte un professeur et une salle à chaque séance, en respectant **toutes** les règles strictes. Quand c'est impossible, il dit pourquoi et propose des solutions. Le Responsable planning garde la main : il ajuste le résultat, l'outil recalcule autour de ses choix, puis il exporte le planning en Excel ou en PDF.

## 2. Utilisateur cible

### 2.1 Tâches à accomplir
- **Fonctionnel** : produire en quelques minutes un planning de session complet et sans erreur.
- **Fonctionnel** : absorber un imprévu (jour férié, absence) sans tout refaire.
- **Émotionnel** : ne plus craindre de découvrir une erreur le jour J, devant un groupe sans professeur.
- **Social** : diffuser aux professeurs, à l'accueil et à la direction un planning fiable et lisible.

### 2.2 Non-utilisateurs (V1)
- Les professeurs : ils reçoivent les exports et ne se connectent pas.
- Les étudiants, l'accueil et la direction : ils reçoivent seulement les exports.

### 2.3 Parcours utilisateurs clés

- **UJ-1. Nadia prépare le planning de mars.**
  - **Contexte :** fin février, Nadia doit publier le planning de mars : les intensifs du matin (une douzaine de groupes) et les cours du soir.
  - **Point de départ :** elle est connectée. Établissement, professeurs et types de cours sont déjà configurés depuis le mois précédent.
  - **Parcours :**
    1. Elle crée les sessions de mars : intensifs du matin et cours du soir.
    2. Elle vérifie les jours fériés.
    3. Elle met à jour deux disponibilités et saisit une absence.
    4. Elle crée les groupes avec leur niveau.
    5. Elle lance la génération.
  - **Moment clé :** en moins de 2 minutes, le planning s'affiche, avec la mention « 0 violation » et la charge de chaque professeur.
  - **Issue :** elle exporte le PDF par professeur et l'Excel général, puis les envoie.
  - **Cas limite :** le jeudi 19 est férié. L'outil liste les séances touchées, et Nadia choisit l'allongement des autres séances de la semaine.

- **UJ-2. Nadia se heurte à une combinaison impossible.**
  Elle ajoute un groupe C1. La génération échoue. L'outil affiche : « Groupe C1-matin : aucun professeur autorisé en C1 n'est disponible le mardi. » Il propose trois pistes : autoriser le C1 pour un autre professeur, rendre disponible le professeur concerné, ou retirer le groupe. Nadia autorise le C1 pour Claire et relance la génération, qui réussit.

- **UJ-3. Nadia ajuste à la main, puis remplace une absente.**
  La direction demande que Marc garde le groupe B1 du matin. Nadia l'y affecte à la main et relance le calcul : l'outil conserve cette affectation et recalcule le reste. En milieu de session, Sophie est absente deux jours. L'outil propose les remplaçants libres, autorisés et dont la charge le permet. Nadia en choisit un et réexporte.

## 3. Glossaire

- **Établissement** : une Alliance française cliente, avec son **pays**. Une installation en accueille plusieurs ; leurs données sont strictement isolées les unes des autres.
- **Responsable planning** : utilisateur de l'application, qui a accès à un ou plusieurs établissements (dans les parcours ci-dessous : Nadia, personnage fictif). Il travaille toujours dans un seul établissement à la fois.
- **Salle** : lieu d'enseignement, défini par son nom. Le produit ne gère ni capacité ni équipement.
- **Niveau** : niveau du CECRL (A1, A2, B1, B2, C1, C2) [HYPOTHÈSE : les sous-niveaux comme A1.1 ne sont pas gérés en V1].
- **Type de cours** : modèle créé par le Responsable planning, par exemple « Intensif matin ». Il fixe la **durée de session**, le **volume horaire** par groupe et les **horaires fixes** (jours de la semaine, heure de début et heure de fin).
- **Session** : période pendant laquelle un type de cours se déroule, **à l'intérieur d'un mois de planification**. Par exemple, le mois entier pour les intensifs du matin. Des sessions de types de cours différents (matin et soir) se déroulent en parallèle.
- **Mois de planification** : mois planifié d'un seul tenant. Il regroupe **toutes les sessions actives** pendant ce mois, qui partagent les mêmes professeurs et les mêmes salles [HYPOTHÈSE : un mois civil, du 1er au dernier jour]. Chaque mois de planification est **indépendant** : l'outil gère un calendrier mensuel, sans continuité avec le mois précédent ni le suivant.
- **Groupe** : ensemble d'étudiants qui suivent un type de cours, pendant une session et à un niveau donné.
- **Séance** : une occurrence datée de cours pour un groupe, avec une date, une heure de début et une heure de fin. Elle est déduite du type de cours et du calendrier de la session.
- **Professeur** : enseignant défini par ses niveaux autorisés, ses niveaux préférés, ses indisponibilités et son volume horaire prévu.
- **Niveaux autorisés** : niveaux qu'un professeur peut enseigner. C'est une contrainte stricte.
- **Niveaux préférés** : sous-ensemble des niveaux autorisés, à privilégier. C'est une préférence.
- **Indisponibilité récurrente** : créneau hebdomadaire où un professeur ne peut pas enseigner (par exemple tous les mardis de 9 h à 12 h). En dehors de ses indisponibilités et de ses absences, un professeur est **disponible**.
- **Absence** : indisponibilité datée d'un professeur, à n'importe quelles dates. Elle porte sur **un jour** (journée entière par défaut, ou plage horaire) ou sur **une période** de plusieurs jours, par exemple des congés : journées entières par défaut, avec une heure de départ possible le premier jour (départ à 13 h) et une heure de retour possible le dernier jour (retour à 13 h). L'outil ne distingue pas un congé d'une indisponibilité ponctuelle.
- **Volume horaire prévu** : nombre d'heures qu'un professeur doit assurer sur le mois de planification, tous types de cours confondus.
- **Seuil de dépassement** : pourcentage, fixé par le Responsable planning, au-delà duquel le volume horaire prévu d'un professeur ne peut jamais être dépassé.
- **Jour férié** : date sans aucune séance.
- **Affectation** : l'attribution d'un professeur et d'une salle à une séance.
- **Planning** : l'ensemble des affectations d'un mois de planification, pour toutes ses sessions.
- **Contrainte stricte** : règle que tout planning doit respecter sans exception (C-1 à C-8, §4.4).
- **Préférence** : règle que l'outil satisfait le plus possible.
- **Affectation verrouillée** : affectation fixée à la main par le Responsable planning, que le recalcul conserve.
- **Diagnostic** : explication produite quand aucun planning ne respecte toutes les contraintes strictes.
- **Rattrapage** : compensation des heures d'une séance tombant un jour férié, soit par une séance ajoutée en fin de session, soit par l'**allongement** d'autres séances (30 minutes au plus par séance).
- **Sur-emploi / sous-emploi** : écart positif ou négatif entre les heures affectées à un professeur et son volume horaire prévu.

## 4. Fonctionnalités

### 4.1 Configuration de l'établissement
**Description :** le Responsable planning décrit une fois le cadre stable de l'établissement, qu'il réutilise d'une session à l'autre. Réalise UJ-1.

#### FR-1 : Gérer les salles
Le Responsable planning peut créer, modifier et supprimer des salles, avec un nom.
- La suppression d'une salle utilisée dans un planning existant affiche un avertissement et demande une confirmation.

#### FR-2 : Gérer les types de cours
Le Responsable planning peut créer, modifier et supprimer des types de cours, avec un nom, une durée de session, un volume horaire par groupe et des horaires fixes.
- Les horaires fixes indiquent les jours de la semaine, l'heure de début et l'heure de fin. Exemple : du lundi au vendredi, de 9 h à 12 h.
- L'outil signale toute incohérence entre le volume horaire et les horaires sur la durée de session. Exemple : « 60 h prévues, mais les horaires ne permettent que 57 h ».

#### FR-3 : Charger et gérer les jours fériés
Le Responsable planning indique le **pays** de l'établissement. Le système charge alors automatiquement les jours fériés officiels de ce pays pour l'année concernée, à partir d'une **source fiable, gouvernementale de préférence**.
- La source utilisée et sa date de consultation sont affichées avec la liste.
- Le Responsable planning peut **ajouter, supprimer ou corriger** un jour férié, par exemple une fermeture propre à l'Alliance, un jour férié régional ou une date religieuse mobile. Ses corrections priment sur la source.
- Si la source est injoignable, le système le signale et la saisie à la main reste possible.
- Aucune séance n'est planifiée un jour férié.
- [NOTE POUR LE PM] Il n'existe pas de source gouvernementale unique couvrant tous les pays. L'architecture devra choisir les sources : par exemple l'API officielle française pour la France, et un jeu de données reconnu ailleurs. La correction manuelle reste le filet de sécurité.

#### FR-4 : Fixer le seuil de dépassement
Le Responsable planning peut fixer un seuil de dépassement, en pourcentage, valable pour tous les professeurs.
- Le seuil est compris entre 0 % et 100 %. Sa valeur par défaut est 0 % [HYPOTHÈSE].
- [HYPOTHÈSE] Le seuil est le même pour tous les professeurs en V1.

### 4.2 Professeurs
**Description :** chaque professeur a une fiche durable, mise à jour d'une session à l'autre. Réalise UJ-1 et UJ-3.

#### FR-5 : Gérer les professeurs
Le Responsable planning peut créer, modifier et archiver des professeurs, avec un nom, des niveaux autorisés, des niveaux préférés et un volume horaire prévu.
- Les niveaux préférés font obligatoirement partie des niveaux autorisés.
- Un professeur archivé n'est plus proposé dans les nouveaux plannings, mais reste visible dans les plannings passés.

#### FR-6 : Saisir les indisponibilités récurrentes
Le Responsable planning peut définir, pour chaque professeur, ses créneaux hebdomadaires d'indisponibilité. Sans indisponibilité, un professeur est disponible sur tous les créneaux.
- Une saisie visuelle sur une grille de la semaine est attendue [HYPOTHÈSE, à préciser en UX].

#### FR-7 : Saisir les absences
Le Responsable planning peut saisir une absence pour un professeur, à tout moment et à n'importe quelles dates : un jour (journée entière par défaut, ou plage horaire) ou une période (journées entières par défaut, heure de départ le premier jour et heure de retour le dernier jour possibles).
- Une absence saisie après la génération, sur la fiche du professeur ou dans le mois, déclenche le remplacement (FR-19) pour les séances concernées.

### 4.3 Sessions et groupes
**Description :** chaque session regroupe ce qui sera planifié. Réalise UJ-1.

#### FR-8 : Créer une session
Le Responsable planning peut créer une session, avec un type de cours et une date de début. La date de fin se déduit de la durée de session.
- [HYPOTHÈSE] Une nouvelle session peut être créée en dupliquant les groupes de la précédente.

#### FR-9 : Gérer les groupes
Le Responsable planning peut créer, modifier et supprimer les groupes d'une session, avec un nom et un niveau.

#### FR-10 : Déduire les séances
Le système génère les séances de chaque groupe à partir des horaires fixes du type de cours et du calendrier de la session, en excluant les jours fériés.
- Le système liste les séances retirées à cause d'un jour férié, pour permettre le rattrapage (FR-17).

### 4.4 Génération du planning
**Description :** c'est le cœur du produit. Le système affecte à chaque séance un professeur et une salle, en respectant toutes les contraintes strictes et en maximisant les préférences. Réalise UJ-1.

#### FR-11 : Lancer la génération
Le Responsable planning peut lancer la génération du planning d'un mois de planification. Toutes les sessions actives sur le mois (cours du matin, cours du soir, de types différents) sont calculées **ensemble**, car elles partagent les mêmes professeurs et les mêmes salles.
- Les affectations verrouillées (FR-21) sont conservées telles quelles.
- Le résultat est soit un planning complet, soit un diagnostic (FR-15). Jamais un planning partiel présenté comme valide.

#### FR-12 : Respecter les contraintes strictes
Tout planning produit respecte, sans exception, les contraintes suivantes :
- **C-1** : un professeur n'a jamais deux séances qui se chevauchent.
- **C-2** : un professeur n'est jamais affecté pendant une indisponibilité récurrente, ni pendant une absence.
- **C-3** : un professeur n'est jamais affecté à un groupe dont le niveau ne fait pas partie de ses niveaux autorisés.
- **C-4** : une salle n'accueille jamais deux séances qui se chevauchent.
- **C-5** : chaque séance a exactement un professeur et une salle.
- **C-6** : sur le mois de planification, les heures affectées à un professeur ne dépassent jamais son volume horaire prévu multiplié par (1 + seuil de dépassement).
- **C-7** : une séance n'est jamais allongée de plus de 30 minutes.
- **C-8** : toutes les séances d'un groupe ont lieu dans la **même salle** pendant toute la session, séances de rattrapage comprises.

Deux séances qui se touchent sans se chevaucher (10 h–12 h, puis 12 h–14 h) sont autorisées [HYPOTHÈSE : aucun temps de battement entre deux séances].

#### FR-13 : Maximiser les préférences
Parmi les plannings valides, le système retient celui qui satisfait le mieux les préférences.
- **P-1** : affecter les professeurs à leurs niveaux préférés.
- **P-2** : garder le même professeur pour toutes les séances d'un groupe sur la session.
- **P-3** : réduire les trous dans la journée d'un professeur.
- **P-4** : se rapprocher du volume horaire prévu de chaque professeur, pour limiter le sur-emploi comme le sous-emploi.
- **Ordre de priorité, du plus au moins important :** P-4, P-2, P-3, P-1. Une préférence n'est jamais sacrifiée au profit d'une préférence de rang inférieur.
- Vérification : sur un jeu de données de référence, le planning retenu n'est battu par aucun autre planning valide selon cet ordre de priorité.
- L'ordre n'est pas réglable par l'utilisateur en V1.

#### FR-14 : Vérifier le planning
Le système revérifie chaque planning contre C-1 à C-8, de façon indépendante du calcul, avant de l'afficher et avant tout export.
- Le planning affiche son statut de conformité, par exemple « 0 violation ».
- Si une violation est détectée, quelle que soit son origine, elle est désignée précisément (blocage de l'export : FR-26).

**Exigence non fonctionnelle propre à cette fonctionnalité :** la génération d'un mois de planification de 15 professeurs et 20 groupes, tous types de cours confondus, se termine en moins de 2 minutes [HYPOTHÈSE sur le nombre de groupes].

### 4.5 Diagnostic d'infaisabilité
**Description :** quand aucun planning valide n'existe, le Responsable planning comprend pourquoi et sait quoi changer. Réalise UJ-2.

#### FR-15 : Expliquer ce qui bloque
Quand aucun planning ne respecte toutes les contraintes strictes, le système affiche un diagnostic. Celui-ci nomme les groupes, les séances, les professeurs ou les salles en cause, ainsi que les contraintes en conflit, en langage clair.
- Exemple attendu : « Groupe C1-matin, mardi 9 h–12 h : aucun professeur autorisé en C1 n'est disponible. »
- Le diagnostic présente un ensemble de causes **minimal** : lever une seule de ces causes rend le problème faisable, ou fait changer le diagnostic. Il ne liste pas toutes les contraintes.

#### FR-16 : Proposer des solutions
Pour chaque cause, le système propose au moins une modification qui lèverait le blocage. Exemples : autoriser un niveau pour un professeur, retirer une indisponibilité, libérer une salle, relever le seuil de dépassement, retirer un groupe.
- Les propositions ne s'appliquent jamais automatiquement. Le Responsable planning choisit, puis relance la génération.

### 4.6 Jours fériés et remplacements
**Description :** l'outil absorbe les imprévus sans tout refaire. Réalise UJ-1 (cas limite) et UJ-3.

#### FR-17 : Rattraper les séances d'un jour férié
Pour chaque groupe qui a perdu des heures à cause d'un jour férié, le Responsable planning choisit le mode de rattrapage :
- **en fin de session** : le système ajoute une séance au prochain jour prévu par les horaires fixes du type de cours, après la dernière séance de la session. Cette séance fait partie de la session, reste dans le mois de planification, et garde la même salle (C-8). S'il n'y a plus de jour possible dans le mois, les heures sont comptées comme manquantes ;
- **par allongement** : le système répartit les heures perdues sur les autres séances de la session, à raison de 30 minutes au plus par séance (C-7).
- Si aucun des deux modes ne permet de rattraper toutes les heures, le système l'indique et chiffre les heures manquantes.
- [HYPOTHÈSE] Pour l'allongement, les séances de la même semaine sont utilisées en priorité.

#### FR-18 : Recalculer après un rattrapage
Les séances ajoutées ou allongées respectent C-1 à C-8, dont la même salle (C-8). Le professeur et la salle doivent donc être libres plus longtemps.

#### FR-19 : Proposer un remplaçant
Quand une absence touche des séances déjà affectées, le système propose, pour chacune, la liste des remplaçants possibles. Un remplaçant est un professeur libre sur ce créneau, autorisé pour le niveau du groupe, et dont la charge reste dans le seuil de dépassement après remplacement (C-6).
- Les candidats sont triés : les professeurs qui ont ce niveau parmi leurs niveaux préférés passent en premier, puis ceux dont la charge est la plus faible [HYPOTHÈSE].
- S'il n'existe aucun candidat, le système l'indique et propose les mêmes pistes que FR-16.

#### FR-20 : Valider un remplacement
Le Responsable planning choisit un remplaçant parmi les candidats. Aucun remplacement ne s'applique sans sa validation. Les autres affectations restent inchangées.

### 4.7 Ajustement manuel
**Description :** le Responsable planning garde le dernier mot. Réalise UJ-3.

#### FR-21 : Modifier et verrouiller une affectation
Le Responsable planning peut changer le professeur ou la salle d'une séance. Toute modification manuelle devient une affectation verrouillée.
- Une modification qui violerait une contrainte stricte est refusée, avec la contrainte en cause indiquée.
- Le Responsable planning peut déverrouiller une affectation.
- [HYPOTHÈSE] On peut verrouiller une seule séance ou toutes les séances d'un groupe sur la session.

#### FR-22 : Recalculer autour des affectations verrouillées
Le Responsable planning peut relancer la génération. Le système conserve toutes les affectations verrouillées et recalcule les autres.
- Si les affectations verrouillées rendent le planning impossible, le diagnostic (FR-15) les désigne comme cause possible.

### 4.8 Charge des professeurs
**Description :** la charge de chaque professeur est visible en permanence.

#### FR-23 : Afficher le sur-emploi et le sous-emploi
Pour chaque professeur, le système affiche les heures affectées sur le mois de planification, son volume horaire prévu, l'écart en heures et en pourcentage, et la marge restante avant le seuil de dépassement.
- Un repère visuel distingue trois situations : sous-emploi, conforme, sur-emploi dans le seuil.

### 4.9 Export
**Description :** le planning sort de l'outil sous des formats que tout le monde sait ouvrir. Réalise UJ-1.

#### FR-24 : Exporter en Excel
Le Responsable planning peut exporter un planning valide en fichier Excel (.xlsx), selon trois vues : générale, par professeur, par salle.
- [HYPOTHÈSE] Le fichier contient un onglet par vue, et un onglet par professeur dans la vue « par professeur ».

#### FR-25 : Exporter en PDF
Le Responsable planning peut exporter un planning valide en PDF, selon les mêmes trois vues, dans une mise en page imprimable au format A4 paysage [HYPOTHÈSE].

#### FR-26 : Interdire l'export d'un planning non conforme
L'export est impossible tant que la vérification (FR-14) signale une violation.

### 4.10 Accès
#### FR-27 : Se connecter
Le Responsable planning accède à l'application avec son compte, protégé par un identifiant et un mot de passe.
- Les comptes et les établissements sont créés par l'exploitant de l'installation (pas d'inscription en libre-service en V1). Il n'y a pas de rôles en V1 : tout compte rattaché à un établissement peut tout y faire.

#### FR-28 : Choisir l'établissement
Un compte est rattaché à un ou plusieurs établissements. Le Responsable planning choisit celui dans lequel il travaille ; il ne voit et ne modifie jamais les données d'un établissement auquel il n'est pas rattaché.
- Avec un seul établissement, aucun choix n'est demandé.

## 5. Exigences non fonctionnelles transverses

- **Exactitude** : zéro violation de C-1 à C-8 dans tout planning affiché ou exporté. C'est l'exigence la plus importante du produit.
- **Performance** : la génération se termine en moins de 2 minutes (voir FR-14). L'affichage d'un planning et les exports prennent moins de 5 secondes [HYPOTHÈSE].
- **Plateforme** : application web, utilisée sur ordinateur, dans un navigateur récent (Chrome, Edge, Firefox) [HYPOTHÈSE : ni tablette ni mobile en V1].
- **Langue** : interface et exports en français [HYPOTHÈSE].
- **Disponibilité** : application accessible en ligne [HYPOTHÈSE]. Une interruption ponctuelle est acceptable : il n'y a pas d'astreinte.
- **Durabilité des données** : sauvegarde au moins quotidienne. Aucune perte de configuration d'une session à l'autre.
- **Sécurité** : tous les échanges passent en **HTTPS**, avec un certificat gratuit (de type Let's Encrypt) renouvelé automatiquement. Les mots de passe ne sont jamais stockés en clair (hachage avec un algorithme reconnu).

## 6. Contraintes et garde-fous

- **Données personnelles (RGPD)** : l'application stocke des noms de professeurs et leurs absences. Ces données doivent rester **minimales** : pas de motif d'absence, pas de coordonnées. Elles sont **hébergées dans l'Union européenne**, de façon conforme au RGPD, quel que soit le pays de l'Alliance.
- **Coût** : budget d'hébergement modeste, adapté à quelques établissements sur une même installation [HYPOTHÈSE].

## 7. Non-objectifs

- Ce n'est **pas** un logiciel de gestion d'école : pas d'inscriptions, de facturation, de paie ni de présences.
- Ce n'est **pas** un outil collaboratif : pas d'accès pour les professeurs ni pour les étudiants.
- Ce n'est **pas** un agenda : pas de synchronisation avec Google ou Outlook, pas de notifications.
- Le système ne gère **ni la capacité ni les équipements** des salles : c'est un puzzle d'attribution de cours, rien d'autre.
- Le système ne **choisit pas les horaires** : ils sont fixés par le type de cours.

## 8. Périmètre du MVP

### 8.1 Inclus
Toutes les fonctionnalités de FR-1 à FR-28.

### 8.2 Exclus du MVP
- **Fonctions de commercialisation** : rôles, double authentification, récupération du mot de passe par courriel, journal d'audit des connexions, export et effacement des données d'un seul établissement, inscription en libre-service, facturation. Prévues dans un epic dédié (epic 8), après la V1.
- **Import depuis Excel** des professeurs et des groupes : avec 10 à 15 professeurs, la saisie à la main suffit [HYPOTHÈSE].
- **Seuil de dépassement par professeur** et **ordre des préférences réglable**.
- **Saisie des disponibilités par les professeurs eux-mêmes** : prévue en V2 (voir la vision du brief).

## 9. Indicateurs de réussite

**Principaux**
- **SM-1** : taux de plannings exportés avec 0 violation. Cible : 100 %. Valide FR-12, FR-14 et FR-26.
- **SM-2** : temps total pour produire le planning d'un mois de planification, saisie des changements comprise. Cible : moins de 30 minutes par mois de planification, contre 5 heures aujourd'hui [HYPOTHÈSE sur la cible]. Valide FR-11 et FR-8.

**Secondaires**
- **SM-3** : part des générations infaisables résolues par le Responsable planning grâce au diagnostic, sans retour à Excel. Cible : au moins 90 %. Valide FR-15 et FR-16.
- **SM-4** : abandon de l'Excel manuel dès la première session construite avec l'outil. Valide l'ensemble.

**Indicateurs à ne pas optimiser**
- **SM-C1** : le nombre de préférences satisfaites. Il ne doit jamais être gagné aux dépens des contraintes strictes ni du temps de calcul. Contrebalance SM-2.
- **SM-C2** : le nombre d'affectations verrouillées. Un nombre élevé signale que l'outil ne répond pas au besoin, et non que l'utilisateur est engagé. Contrebalance SM-2.

## 10. Questions ouvertes

1. **Le planning Excel actuel** : un exemple aiderait à calquer la présentation des exports. Ce point ne bloque pas la suite.

## 11. Index des hypothèses

| Section | Hypothèse |
|---|---|
| §3 | Pas de sous-niveaux du CECRL (A1.1…) en V1 |
| §3 | Le mois de planification est un mois civil |
| FR-4 | Le seuil de dépassement vaut 0 % par défaut et s'applique à tous les professeurs |
| FR-6 | Les indisponibilités récurrentes se saisissent sur une grille de la semaine |
| FR-8 | Une session peut se créer en dupliquant les groupes de la précédente |
| FR-12 | Aucun temps de battement entre deux séances |
| FR-14 | Le test de performance porte sur environ 20 groupes |
| FR-17 | L'allongement utilise en priorité les séances de la même semaine |
| FR-19 | Les remplaçants sont triés par niveau préféré, puis par charge |
| FR-21 | On peut verrouiller une séance ou tout un groupe |
| FR-24 / FR-25 | Structure des onglets Excel ; PDF au format A4 paysage |
| FR-27 | Pas de rôles ; comptes et établissements créés par l'exploitant |
| §5 | Ordinateur seulement ; interface en français ; application en ligne ; exports en moins de 5 secondes |
| §6 | Budget modeste |
| §8.2 | Pas d'import depuis Excel |
| SM-2 | Cible de moins de 30 minutes par mois de planification |
