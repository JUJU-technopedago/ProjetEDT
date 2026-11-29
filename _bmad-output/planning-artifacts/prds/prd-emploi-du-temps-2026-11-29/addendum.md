---
title: "Addendum PRD — emploi du temps"
created: 2026-11-29
updated: 2026-11-29
---

# Addendum : notes techniques pour l'architecture

Ces pistes sont reprises de l'addendum du brief. Elles restent à décider à l'étape architecture.

- **Moteur :** programmation par contraintes, avec OR-Tools CP-SAT comme piste. C-1 à C-8 sont des contraintes dures, P-1 à P-4 un objectif pondéré.
  - **C-1 et C-4** : contrainte *no-overlap* par professeur et par salle, sur des intervalles optionnels.
  - **C-6** : somme mensuelle des durées affectées ≤ volume prévu × (1 + seuil).
- **Diagnostic (FR-15) :** chaque contrainte reçoit une variable d'activation (*assumption literal*). En cas d'échec, CP-SAT renvoie un noyau d'infaisabilité, qui est traduit en messages lisibles.
- **Verrouillage (FR-21 et FR-22) :** les affectations verrouillées sont fixées avant la résolution.
- **Vérification indépendante (FR-14) :** un vérificateur séparé du solveur, simple et testé unitairement, sert de garde-fou avant tout export.
- **Exports :** génération Excel et PDF côté serveur. Les bibliothèques restent à choisir.
- **Existant :** un modèle React + Vite + TypeScript se trouve dans `app/`. Pour un solveur en Python, il faudrait un backend séparé, ou une alternative en JavaScript. C'est à arbitrer.
- **Jours fériés (FR-3) :** il n'existe pas de source gouvernementale unique pour tous les pays. Piste : un adaptateur par source.
  - **France :** l'API officielle `calendrier.api.gouv.fr/jours-feries`.
  - **Ailleurs :** la source officielle du pays quand elle existe, sinon un jeu de données ouvert et reconnu (par exemple Nager.Date, ou la bibliothèque Python `holidays`).
  - La source est toujours affichée, et la correction manuelle reste possible.
- **C-8 (même salle) :** il suffit d'une seule variable « salle » par groupe et par session, au lieu d'une par séance. Cela réduit aussi la taille du problème.
