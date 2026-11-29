---
title: 'Revue de réconciliation PRD → spine — emploi du temps'
reviewed: ARCHITECTURE-SPINE.md (draft, 2026-11-29)
against: prds/prd-emploi-du-temps-2026-11-29/prd.md + addendum.md
date: 2026-11-29
---

# Revue de réconciliation PRD → spine

## Verdict

La spine couvre bien le cœur du PRD : règles C-1..C-8 centralisées (AD-4), statut jamais stocké et export bloqué (AD-5, FR-26), verrous (AD-6, AD-8), ordre lexicographique P-4 > P-2 > P-3 > P-1 (AD-8, conforme au PRD alors que l'addendum parlait d'objectif pondéré), C-8 par salle de groupe (AD-11), jours fériés avec surcouche (AD-12), exports issus d'un seul modèle (AD-13), HTTPS, Argon2id, sauvegarde quotidienne, journaux sans noms. Plusieurs exigences discrètes n'ont pourtant pas de place au niveau de l'architecture, et une règle de la spine (revérification sur les données actuelles et séances recalculées) contredit en pratique la tenue des **plannings passés**. Il faut corriger la spine avant de découper les stories.

Gravités : critique / élevée / moyenne / faible.

## Constats

### R-1 — Les plannings passés ne sont pas stables : archivage et historique contredits (élevée)

**Exigences :** FR-5 (« un professeur archivé […] reste visible dans les plannings passés »), §3 (mois de planification **indépendants**), FR-1 (suppression d'une salle utilisée), FR-2 (modification d'un type de cours), FR-4 (seuil), NFR durabilité (« aucune perte de configuration d'une session à l'autre »).

**Constat :** AD-5 revérifie chaque planning sur les données **actuelles**. AD-11 recalcule les séances à partir du type de cours, des jours fériés et des choix **actuels**. Le volume prévu (`planned_minutes`), les disponibilités, les niveaux et le seuil sont des attributs globaux, sans date. Donc, dès qu'on modifie les horaires d'un type de cours, le seuil, le volume d'un professeur ou ses niveaux, ou qu'on supprime une salle, les mois **passés** changent :
- leurs séances changent, et leurs affectations deviennent orphelines (`SEANCE_INEXISTANTE`) ;
- ils affichent des violations C-2, C-3 ou C-6 ;
- ils ne sont plus exportables.

L'exigence « reste visible dans les plannings passés » n'est donc pas tenue, et l'indépendance des mois est rompue dans l'autre sens : le mois suivant modifie le précédent. Par ailleurs, aucune règle ne dit qu'un professeur archivé est **exclu** du `ProblemSnapshot` et des candidats FR-19, ni ce que deviennent ses affectations dans un mois en cours.

**Correctif suggéré :** ajouter un AD sur le cycle de vie d'un mois. Par exemple :
- un mois clos (ou passé) est figé : on copie les entrées utiles (type de cours, attributs des professeurs, seuil, jours fériés effectifs, salle), ou on les versionne par mois ;
- on vérifie et on exporte ce mois sur cette copie ;
- seul un mois ouvert est revérifié sur les données courantes.

Il faut aussi énoncer la règle d'exclusion des professeurs archivés (snapshot, candidats) et le comportement des suppressions en cascade : salle (clé étrangère `SET NULL`, ou suppression interdite si un mois clos l'utilise), type de cours, groupe.

### R-2 — Le dénouement de la génération n'est pas totalement défini : délai dépassé sans solution, optimalité, temps du diagnostic (élevée)

**Exigences :** FR-11 (« soit un planning complet, soit un diagnostic. Jamais un planning partiel présenté comme valide »), FR-13 (« sur un jeu de référence, le planning retenu n'est battu par aucun autre planning valide »), NFR < 2 min.

**Constats :**
1. **Délai dépassé sans solution.** Si CP-SAT atteint 110 s sans trouver de solution (statut UNKNOWN), il n'y a ni planning ni noyau d'infaisabilité. AD-7 ne prévoit qu'`échouée`, sans code ni message pour ce cas. Or le PRD n'admet que deux issues. Il faut un code dédié, par exemple `DELAI_DEPASSE`, sans diagnostic, présenté explicitement comme « ni planning ni diagnostic », et exclu du cas « infaisable ».
2. **Optimalité.** AD-8 accepte « la meilleure trouvée » à chaque niveau lexicographique. C'est compatible avec le temps imposé, mais pas avec la vérification de FR-13 sans réserve. De plus, les métriques de P-1..P-4 (forme de l'écart pour P-4, définition d'un « trou » pour P-3) ne sont fixées nulle part et vivent implicitement dans `adapters/solver`. On ne peut alors vérifier l'optimalité de façon indépendante, comme FR-14 le fait pour les contraintes.
   - **Correctif :** définir les fonctions de score P-1..P-4 dans le domaine, comme fonctions pures que le solveur reproduit.
   - **Correctif :** exiger qu'une génération réussie enregistre si l'optimum est **prouvé** ou seulement **atteint au mieux**.
   - **Correctif :** faire de l'optimum prouvé sur le jeu de référence un critère de la CI.
3. **Temps du diagnostic.** Réduire le noyau à un ensemble minimal (AD-8) demande plusieurs résolutions successives. Rien ne dit que ce travail tient dans le budget de 110 s et les 2 min de la NFR. Il faut l'inclure explicitement dans le budget, ou lui donner un budget à part et annoncé.

### R-3 — Les sorties de `domain/lessons` n'ont pas de contrat : heures manquantes (FR-17), séances retirées (FR-10), incohérence volume/horaires (FR-2) (moyenne)

**Exigences :** FR-2 (« 60 h prévues, mais les horaires ne permettent que 57 h »), FR-10 (liste des séances retirées), FR-17 (« le système l'indique et chiffre les heures manquantes »).

**Constat :** AD-11 fixe le calcul des séances, mais pas ce que ce calcul **rend** en plus des séances. Aucun AD ne précise :
- que la fonction pure renvoie aussi les séances retirées pour jour férié, les minutes manquantes par groupe et l'écart entre le volume et les horaires d'un type de cours ;
- que ces résultats sont des **avertissements** `{code, params}` (AD-9), par exemple `HEURES_MANQUANTES {group_id, minutes}` et `VOLUME_INCOHERENT {course_type_id, planned_minutes, possible_minutes}`, recalculés à chaque lecture comme le statut d'AD-5 ;
- si un planning avec des heures manquantes est exportable, et si l'export les mentionne. Le PRD ne bloque pas l'export, mais l'information doit atteindre les destinataires sans qu'un manque passe pour une session complète ;
- ce que deviennent les **verrous** dont la séance a disparu (changement de jour férié ou de rattrapage). AD-8 les fixe comme égalités, mais une séance qui n'existe plus ne peut pas être fixée. Il faut une règle : verrou orphelin = cause de diagnostic, ou retrait signalé.

Le cas FR-17 de séance ajoutée en fin de session hors du mois est couvert par le principe des mois indépendants, mais la spine ne pose pas l'invariant « session et rattrapages restent dans le mois de planification ». Il faut aussi l'énoncer pour FR-8 : une date de fin déduite qui dépasse la fin du mois doit être refusée ou signalée.

### R-4 — Données personnelles : le lieu de la sauvegarde et l'effacement ne sont pas garantis (moyenne)

**Exigence :** §6 RGPD (« hébergées dans l'Union européenne […] quel que soit le pays de l'Alliance », données minimales).

**Constats :**
- **Lieu de la sauvegarde.** AD-14 envoie la base vers un stockage S3 **hors serveur**, et le Deferred laisse le fournisseur ouvert (« Oracle Object Storage gratuit, ou autre »). La spine n'impose pas que ce stockage soit dans l'UE. La sauvegarde contient les noms et les absences : c'est le même garde-fou que pour l'hébergement. **Correctif :** ajouter dans AD-14 ou AD-15 « stockage de sauvegarde en région UE » comme invariant, et pas seulement comme choix différé.
- **Effacement.** « Un professeur est archivé, jamais supprimé » (AD-14) ne laisse aucune voie pour effacer ou anonymiser un ancien professeur, ni pour supprimer ses absences passées. **Correctif :** prévoir une anonymisation (nom remplacé, absences purgées) qui garde l'historique des plannings, compatible avec R-1.

### R-5 — La NFR « affichage et exports en moins de 5 s » n'a ni décision ni test (moyenne)

**Exigence :** §5 Performance (« L'affichage d'un planning et les exports prennent moins de 5 secondes »).

**Constat :** la spine a un jeu de référence pour la génération (moins de 2 min), mais rien pour l'affichage ou l'export. Or AD-5 relance le vérificateur à chaque lecture et à chaque export. AD-13 rend le PDF avec WeasyPrint, qui peut produire une page par professeur et par vue, sur une instance ARM gratuite. Rien ne dit si l'export est synchrone (une requête HTTP) ou passe par une tâche, comme la génération. **Correctif :** dans les conventions Tests et CI, ajouter un test de référence (15 professeurs, 20 groupes) : lecture du planning avec vérification, xlsx et PDF des trois vues, chacun en moins de 5 s sur l'architecture cible. Énoncer aussi que l'export est synchrone tant que ce budget tient.

### Constats secondaires

| # | Gravité | Exigence | Manque ou contradiction | Correctif suggéré |
| --- | --- | --- | --- | --- |
| R-6 | moyenne | FR-14, AD-5, AD-7 | Le snapshot est figé, mais seules les actions **sur les affectations** sont refusées pendant une génération. Une absence, une disponibilité, un jour férié ou un type de cours modifié pendant le calcul est ensuite écrasé par un résultat calculé sur des données périmées. Le vérificateur le signalera, mais l'utilisateur verra « réussie » suivie de violations. | À la fin de la génération, comparer l'empreinte du snapshot à celle des données actuelles. Si elles diffèrent, marquer le run `perimee` (ou refuser l'écriture), ou bien bloquer toute écriture sur le mois pendant la génération. |
| R-7 | moyenne | FR-15 (exemple au niveau de la séance), FR-16, FR-19 | Les littéraux d'hypothèse sont posés par `(contrainte, entité)` : professeur, salle, groupe, verrou. L'exemple attendu (« Groupe C1-matin, mardi 9 h–12 h : aucun professeur autorisé en C1 n'est disponible ») demande d'agréger le noyau au niveau du **groupe et du créneau**. Sinon, on obtient une liste C-2/C-3 par professeur, peu lisible. Par ailleurs, les **pistes** (FR-16) vivent dans `adapters/solver` selon la carte, alors que FR-19 (« aucun candidat », mêmes pistes) en a besoin hors du solveur. | Placer la correspondance cause → pistes dans le domaine, pour la partager entre FR-16 et FR-19. Préciser la règle d'agrégation du noyau en causes lisibles, au niveau du groupe et du créneau. |
| R-8 | faible | FR-21, C-8 | FR-21 permet de « changer la salle **d'une séance** ». AD-11 fait de la salle un attribut du groupe, ce qui est cohérent avec C-8 mais réinterprète FR-21 : changer la salle d'une séance change celle de toute la session. | Écrire explicitement cette lecture dans AD-11, et la remonter au PRD ou à l'UX. |
| R-9 | faible | FR-23 (repères) | Les trois situations (sous-emploi, conforme, sur-emploi dans le seuil) et la marge sont calculées dans `domain/workload`. Mais « conforme » n'est pas défini (égalité stricte ou tolérance), et rien ne dit que la catégorie est renvoyée par le serveur sous forme de code. Selon AD-1, la SPA ne doit pas la calculer. La charge doit aussi suivre la règle d'AD-5 : calculée à la lecture, jamais stockée. | Ajouter ces deux points à AD-4 ou à la carte des capacités. Faire trancher la tolérance par le PRD ou l'UX. |
| R-10 | faible | FR-20, FR-21 | Rien ne dit si un remplacement validé devient une affectation **verrouillée**. FR-21 dit « toute modification manuelle », mais une relance FR-22 pourrait défaire le remplacement. | Le préciser dans AD-6. |
| R-11 | faible | FR-7 | « Une absence saisie après la génération déclenche le remplacement ». La spine couvre la détection (violation C-2 par le vérificateur) et les candidats (AD-4), mais pas le déclenchement. | Préciser que la réponse à la saisie d'une absence renvoie les séances touchées (codes) qui mènent à FR-19. |
| R-12 | faible | FR-3 | « Si la source est injoignable, le système le signale ». Aucun code n'est prévu dans AD-12. | Prévoir le code `SOURCE_FERIES_INJOIGNABLE` et le repli sur la saisie manuelle. |
| R-13 | faible | §9 SM-1..SM-3 | Aucun événement journalisé ne permet de mesurer les indicateurs : exports et nombre de violations, générations infaisables puis résolues, durée. | Lister quelques événements JSON (identifiants seulement) dans la convention de journalisation. |
| R-14 | faible | forme | AD-8, AD-11 et AD-17 n'ont pas la marque [ADOPTED], alors qu'ils portent des exigences clés (FR-13, C-8). | Statuer avant de finaliser. |

## Points vérifiés et conformes

- **FR-26 et NFR exactitude :** l'export revérifie et refuse côté serveur (AD-5, AD-13).
- **FR-11 « jamais partiel » :** côté solveur, AD-7 (sortie complète ou diagnostic) et AD-6 (une seule transaction, verrous intacts) le garantissent. Côté vérificateur, C-5 couvre une séance sans affectation, à condition qu'il parcoure les **séances calculées** et pas seulement les affectations ; cela mérite une phrase dans AD-4. Restent R-2 (délai dépassé) et R-6 (données périmées).
- **FR-13 :** l'ordre est lexicographique et non réglable, ce qui est conforme.
- **FR-16 « jamais appliquées automatiquement » :** implicitement garanti par AD-6 (deux seuls chemins d'écriture).
- **FR-22 :** les verrous sont pris comme causes de diagnostic (AD-8).
- **FR-3 :** source affichée, corrections prioritaires, pas d'appel réseau pendant la génération (AD-12).
- **Non-objectifs :** la spine n'ajoute ni notification, ni synchronisation d'agenda, ni accès pour les professeurs, ni capacité de salle, ni choix d'horaires.
- **Hors MVP (§8.2) :** correctement placé dans Deferred.
- **Sécurité, coût, disponibilité, plateforme, langue :** AD-9, AD-15 et AD-16.
