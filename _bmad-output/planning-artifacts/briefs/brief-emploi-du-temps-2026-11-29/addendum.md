---
title: "Addendum — emploi du temps"
created: 2026-11-29
updated: 2026-11-29
---

# Addendum : éléments pour le PRD et l'architecture

## Piste technique pour le moteur de résolution (à valider en architecture)
- Le problème relève de la **programmation par contraintes**. Pour 10 à 15 professeurs, un solveur comme **OR-Tools CP-SAT** est une piste. Il sépare naturellement les contraintes strictes des préférences (objectif à optimiser).
- **Diagnostic d'infaisabilité :** CP-SAT peut renvoyer le petit ensemble de contraintes incompatibles entre elles. C'est la base du message « ce qui bloque » et des solutions proposées.
- **Allongement pour un jour férié :** il faut modéliser un volume d'heures cible par groupe et par semaine, ainsi que des durées de séance variables.

## Éléments du modèle de données évoqués
- **Établissement** : salles (capacité), calendrier des sessions, jours fériés, pourcentage maximal de dépassement du volume horaire des professeurs.
- **Type de cours** (paramétré par l'utilisateur) : durée de session, volume horaire, horaires fixes.
- **Groupe** : type de cours, niveau CECRL, effectif.
- **Professeur** : disponibilités récurrentes, absences ponctuelles, niveaux autorisés, niveaux préférés, volume horaire prévu.

## Règles à modéliser
- Les horaires sont fixés par le type de cours : le solveur affecte un **professeur** et une **salle** à chaque séance.
- **Allongement** : 30 minutes au maximum par séance. Pour un jour férié, l'utilisateur choisit entre rattrapage en fin de session et allongement.
- **Remplacement** : candidat libre sur le créneau, autorisé pour le niveau, dont la charge reste sous le volume prévu plus le pourcentage de dépassement. L'utilisateur valide.
- **Ajustement manuel** : chaque modification devient une contrainte figée, et le reste est recalculé.
