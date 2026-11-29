---
title: "Brief produit — emploi du temps"
status: final
created: 2026-11-29
updated: 2026-11-29
---

# Brief produit — emploi du temps

## Résumé

Chaque session, l'emploi du temps de l'Alliance française est construit **à la main sur Excel**, en **environ 5 heures**. Il faut croiser les disponibilités de 10 à 15 professeurs, les niveaux qu'ils peuvent enseigner, les salles et leur capacité, les absences et les jours fériés. Une erreur passe facilement : un professeur placé sur deux cours à la fois, ou pendant une indisponibilité.

**Emploi du temps** est une application web qui résout ce casse-tête. L'utilisateur décrit son établissement, ses professeurs, ses types de cours et ses contraintes. L'outil calcule un emploi du temps qui respecte **toutes les règles obligatoires, sans exception**, et satisfait au mieux les préférences. Quand une combinaison est impossible, il le signale, explique ce qui bloque et propose des moyens d'en sortir. L'utilisateur peut modifier le planning à la main : l'outil recalcule alors le reste autour de ses choix. Le résultat s'exporte en **Excel** et en **PDF**.

## Le problème

- **5 heures de travail manuel par session.** Les règles sont vérifiées de tête, case par case, dans un tableur.
- **Les erreurs coûtent cher.** Il faut les rattraper au dernier moment.
  - _Fréquentes :_ un professeur en double, ou planifié pendant une absence.
  - _Possibles aussi :_ une salle occupée deux fois, un groupe sans professeur, un professeur sur un niveau qu'il n'enseigne pas, des heures mal réparties entre professeurs.
- **Les semaines particulières compliquent tout.** Avec un jour férié ou une absence, il faut recalculer à la main, trouver un remplaçant et rattraper les heures perdues.
- **Aucun outil n'existe pour ce besoin.** Le fonctionnement d'une Alliance française (niveaux CECRL, intensifs mensuels, groupes, professeurs aux profils variés) est trop spécifique pour les logiciels d'emploi du temps existants.

## La solution

Une application web à **un seul compte**, pour un seul établissement.

### 1. Configuration de l'établissement
- les salles et leur **capacité** ;
- le calendrier des sessions et les **jours fériés** ;
- des **types de cours** que l'utilisateur ajoute et paramètre librement : **durée de session**, **volume d'heures** et **horaires fixes**. Exemple : un intensif du matin, sur une session d'un mois ;
- le **pourcentage maximal de dépassement** du volume d'heures prévu d'un professeur.

### 2. Saisie des données
- **Professeurs** : disponibilités, niveaux autorisés, niveaux préférés, volume d'heures prévu.
- **Groupes** : type de cours, niveau CECRL, effectif.
- **Absences** régulières ou ponctuelles.

### 3. Génération
Les horaires sont fixés par le type de cours. L'outil affecte à chaque séance **un professeur et une salle**.

**Interdictions, sans aucune exception :**
- un professeur jamais sur deux séances à la fois ;
- un professeur jamais pendant une indisponibilité ;
- un professeur jamais sur un niveau qui ne lui est pas autorisé ;
- une salle jamais occupée deux fois au même moment ;
- une salle toujours assez grande pour l'effectif du groupe ;
- aucun groupe sans professeur ;
- un professeur jamais au-delà de son volume d'heures prévu, plus le pourcentage fixé par l'utilisateur ;
- une séance jamais allongée de plus de 30 minutes.

**Préférences, respectées le plus possible :**
- les niveaux préférés des professeurs ;
- d'autres préférences pourront s'ajouter, par exemple limiter les trous dans la journée d'un professeur.

**Jours fériés et absences :**
- un cours qui tombe un **jour férié** est **rattrapé en fin de session**, ou compensé par du **temps supplémentaire les jours de séance**, dans la limite de 30 minutes par séance. **C'est l'utilisateur qui choisit** entre les deux ;
- un professeur en **absence ponctuelle** est **remplacé** : l'outil propose un professeur **libre sur ce créneau**, **autorisé** pour le niveau et **dont la charge horaire le permet**, dans la limite du pourcentage de dépassement. L'utilisateur valide.

**Si une combinaison est impossible :**
- l'outil le signale ;
- il dit précisément ce qui bloque, par exemple : « Le groupe C1 du mardi n'a aucun professeur disponible et autorisé » ;
- il propose des moyens d'en sortir.

### 4. Ajustement manuel
L'utilisateur peut modifier le planning à la main, par exemple déplacer une affectation. Chaque modification devient une **nouvelle contrainte**, et l'outil **recalcule le reste** autour d'elle.

### 5. Suivi de la charge des professeurs
Pour chaque professeur, l'outil affiche le **sur-emploi** ou le **sous-emploi** par rapport à son volume d'heures prévu.

### 6. Export
Le planning s'exporte en **Excel** et en **PDF**, avec trois vues : planning général, planning par professeur, planning par salle.

## Ce qui le distingue

- **Conçu pour une Alliance française** : niveaux CECRL, types de cours paramétrables, intensifs mensuels, rattrapage des jours fériés.
- **Zéro erreur garantie** sur les règles obligatoires, ce qu'Excel ne peut pas offrir.
- **L'utilisateur garde la main** : il ajuste le planning à la main, et l'outil recalcule autour de ses choix.

Le moteur de calcul n'est pas un avantage en soi : des solveurs de contraintes reconnus traitent sans difficulté un problème de cette taille.

## Pour qui

- **Utilisateur unique** : la personne qui construit le planning (Julien).
- **Destinataires des exports** : les professeurs, l'accueil et la direction, qui reçoivent l'Excel ou le PDF.

## Critères de réussite

- **Zéro violation** des interdictions dans tout planning produit, vérifiée automatiquement avant l'export.
- **Moins de 2 minutes** de calcul pour 15 professeurs, contre 5 heures de travail manuel aujourd'hui.
- **L'Excel manuel est abandonné** dès la première session construite avec l'outil.
- **En cas d'impossibilité**, l'utilisateur comprend toujours pourquoi et sait quoi changer.
- **La charge de chaque professeur** est visible d'un coup d'œil, avec les écarts par rapport au volume prévu.

## Périmètre de la V1

**Inclus :** tout ce que décrit la section *La solution* (parties 1 à 6).

**Exclus :**
- plusieurs établissements ou plusieurs comptes ;
- gestion des équipements ;
- accès des professeurs à l'application ;
- synchronisation avec un agenda ;
- inscription des étudiants ;
- facturation et paie.

## Vision

Une fois la V1 adoptée à l'Alliance, l'outil pourrait :
- laisser les professeurs saisir eux-mêmes leurs disponibilités ;
- se synchroniser avec leurs agendas ;
- à plus long terme, être proposé à d'autres Alliances françaises, puisqu'aucun outil n'existe pour elles. Cela demanderait de revoir le choix d'un compte unique.

> **Note du 2026-11-29 :** ce brief a été dépassé par le PRD sur trois points. La capacité des salles est supprimée, la planification est mensuelle et indépendante dun