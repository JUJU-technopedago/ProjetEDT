# Revue qualité du PRD : emploi du temps

## Verdict global
Le PRD est solide sur ce qui compte le plus : les contraintes strictes sont numérotées, testables et revérifiées de façon indépendante (FR-14). Les non-objectifs sont nets, et le vocabulaire est défini dans un glossaire. Le principal risque tient à l'articulation entre la **session** et le **mois de planification**, pour les sessions qui durent plus d'un mois (C-8, P-2, FR-17). C'est un point de modèle de données qui bloquera l'architecture s'il n'est pas tranché. Plusieurs exigences d'optimisation ne sont pas encore testables (FR-13, FR-15).

## Capacité à décider : adéquate
Les décisions sont formulées comme telles (salle unique C-8, refus en FR-21, hébergement UE). Une tension réelle reste rangée en question ouverte n°2 alors qu'elle bloque l'architecture.
### Constats
- **[élevé]** Sessions de plus d'un mois (§10 Q2, C-8, P-2, FR-17) : planifier un mois sans connaître la salle et le professeur du mois précédent peut violer C-8. *Correction :* décider que, pour une session qui continue, la salle du mois précédent est reprise comme affectation verrouillée et que le professeur est repris en priorité (P-2).
- **[moyen]** Rattrapage en fin de session (FR-17) : la séance ajoutée peut tomber après la date de fin, voire le mois suivant. *Correction :* préciser qu'elle se place au prochain jour prévu par les horaires fixes après la dernière séance, et qu'elle fait partie de la session.

## Substance plutôt que décor : solide
Pas de persona décorative. Les parcours servent les fonctionnalités. Les exigences non fonctionnelles sont chiffrées.

## Cohérence stratégique : solide
La thèse « zéro erreur garantie, l'humain garde la main » irrigue FR-12, FR-14, FR-21, FR-26 et SM-1, avec des indicateurs à ne pas optimiser pertinents.

## Clarté du « terminé » : mince
### Constats
- **[élevé]** FR-13 : « retient celui qui satisfait le mieux les préférences ». Ce n'est pas testable sans ordre ni pondération, et « l'ordre est fixé » ne dit pas lequel. *Correction :* fixer un ordre (P-1 > P-2 > P-4 > P-3 [HYPOTHÈSE]) et un critère vérifiable sur un jeu de test de référence.
- **[moyen]** FR-15 : « le plus petit ensemble de causes possible ». Un minimum strict n'est pas garanti. *Correction :* « un ensemble de causes **minimal** : en lever une seule rend le problème faisable, ou change la cause affichée ».
- **[faible]** FR-26 répète la dernière puce de FR-14. *Correction :* garder FR-26 comme exigence et faire référence à FR-14.

## Honnêteté du périmètre : solide
Les non-objectifs et les exclusions sont explicites, et les 17 hypothèses sont indexées. La densité d'éléments ouverts est raisonnable pour un outil interne.

## Utilisabilité en aval : adéquate
### Constats
- **[moyen]** « Semaine type » (§3) est défini mais n'est utilisé dans aucune exigence. C'est un reste du brief. *Correction :* le retirer, puisque les séances sont déduites des horaires fixes (FR-10).
- **[moyen]** UJ-1 « Il crée la session de mars », alors que la génération porte sur le mois, toutes sessions confondues (FR-11). *Correction :* écrire « Il prépare le planning de mars » et mentionner un cours du soir actif.
- **[faible]** « Période de planification », « mois » et « mois planifié » sont employés comme synonymes. *Correction :* définir « mois de planification » comme terme unique.

## Adéquation de la forme : solide
Outil interne, un seul utilisateur : trois parcours courts, c'est proportionné.

## Notes mécaniques
- La numérotation FR-1 à FR-27, C-1 à C-8, P-1 à P-4, SM-1 à SM-4 et SM-C1 à SM-C2 est continue, et les renvois sont résolus.
- Chaque hypothèse inline figure dans l'index, et inversement.
- Sécurité minimale absente des exigences non fonctionnelles : chiffrement des échanges (HTTPS), mots de passe stockés de façon sûre. **[faible]**
- SM-2 et SM-3 n'ont pas de méthode de mesure. Un relevé déclaratif par Julien suffit. **[faible]**
