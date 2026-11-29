---
title: Revue de réconciliation UX → architecture
target: ../ARCHITECTURE-SPINE.md
sources:
  - ../../../ux-designs/ux-emploi-du-temps-2026-11-29/EXPERIENCE.md
  - ../../../ux-designs/ux-emploi-du-temps-2026-11-29/DESIGN.md
  - ../../../ux-designs/ux-emploi-du-temps-2026-11-29/.memlog.md
date: 2026-11-29
scope: manques ou contradictions de niveau architecture uniquement (pas de détail d'écran)
---

# Revue de réconciliation UX → spine d'architecture

## Verdict

La spine couvre bien le cœur des exigences UX (calcul en arrière-plan annulable, statut de conformité recalculé, filtres dans l'URL, tableau virtualisé, annulation par action inverse, codes traduits, police), mais il lui manque **trois éléments de modèle de données** que l'UX rend obligatoires : les valeurs du mois des professeurs, la trace des exports et le stockage du logo. Elle laisse aussi ouverts quelques contrats d'interface : portée du suivi de génération, annulation des tableaux de configuration, session expirée, limite de temps. Aucun de ces manques ne remet le paradigme en cause. Tous se corrigent par des ajouts à des AD existantes ou par une nouvelle AD courte.

Gravités : **Élevée** (un agent construira quelque chose de faux ou d'incompatible), **Moyenne** (deux agents risquent de diverger), **Faible** (précision utile).

## Synthèse

| # | Sujet | Gravité | Statut dans la spine |
|---|---|---|---|
| 1 | Valeurs habituelles et valeurs du mois des professeurs | Élevée | Absent (ER, AD-11) |
| 2 | Statut « Exporté le … · modifié depuis » | Élevée | Absent (aucune trace d'export) |
| 3 | Logo de l'établissement : stockage, sécurité, usage dans les exports | Élevée | Absent |
| 4 | Plannings passés recalculés après modification d'un type de cours | Élevée | Contradiction implicite (AD-11 et AD-5) |
| 5 | « Données modifiées depuis la génération (1 groupe ajouté) » | Moyenne | Partiel (AD-5 : simple empreinte) |
| 6 | Suivi de génération global et Toast hors de la page | Moyenne | Partiel (AD-7) |
| 7 | Limite de temps : 110 s contre 5 min, et délai sans solution | Moyenne | Contradiction |
| 8 | Annuler 10 s : tableaux de configuration, portée groupe, échec de l'inverse | Moyenne | Partiel (AD-17) |
| 9 | Session expirée : retour à la page, saisies non enregistrées | Moyenne | Partiel (AD-16) |
| 10 | Statuts du mois : dérivation et invalidation | Moyenne | Partiel (AD-5) |
| 11 | Reprise des groupes du mois précédent | Moyenne | Absent |
| 12 | Mise en forme des minutes et locale | Moyenne | Partiel (AD-9, AD-10) |
| 13 | Nom du fichier d'export | Faible | Absent |
| 14 | Tableau virtualisé et accessibilité, filtre « violations seulement » | Faible | Partiel |
| 15 | aria-live, thème clair, police | Faible | Couvert ou presque |
| 16 | Récupération du mot de passe, ralentissement des essais | Faible | Absent (renvoyé à l'architecture par l'UX) |

## Constats détaillés

### 1. Valeurs habituelles et valeurs du mois des professeurs (Élevée)

**UX.** La page Établissement porte les valeurs **habituelles** de chaque professeur (volume, disponibilités). À la création d'un mois, elles sont **recopiées** dans le mois, où on les ajuste pour ce mois seulement. On y trouve l'interrupteur « Ce mois-ci », la marque « modifié pour ce mois », les actions « Revenir à l'habituel » et « Enregistrer aussi comme disponibilités habituelles ». Le calcul (C-2, C-6) utilise **les valeurs du mois**. Modifier une valeur habituelle ne change pas les mois déjà créés. Ce sont des décisions de Julien (memlog).

**Spine.** Le diagramme ER ne relie `AVAILABILITY` qu'à `TEACHER`. Il n'existe aucune entité par mois et par professeur (participation, volume du mois, disponibilités du mois). Le glossaire ne définit que `availability` et `planned_minutes`. Le `ProblemSnapshot` (AD-7) ne dit pas quelles valeurs il lit.

**Risque.** Un agent stockera une seule disponibilité par professeur. La copie au mois deviendra alors impossible, ou les mois passés changeront quand on modifie la fiche.

**Correctif suggéré.** Ajouter au modèle une entité `month_teacher` (`planning_month_id`, `teacher_id`, `active`, `planned_minutes`) et `month_availability` (ou des disponibilités avec une portée `habitual` ou `month`). Ajouter une règle à AD-11, ou une AD dédiée : « Le vérificateur, le solveur et la charge ne lisent que les valeurs du mois. Les valeurs habituelles ne servent qu'à initialiser un mois. » Compléter le glossaire (`habitual_*` / `month_*`).

### 2. Statut « Exporté » avec la date du dernier export (Élevée)

**UX.** « Exporté » s'ajoute aux autres statuts, avec la date du dernier export. Il devient « Exporté le … · modifié depuis » si le planning change après l'export (remplacement, modification manuelle).

**Spine.** AD-5 interdit de stocker le statut de conformité, ce qui est cohérent. Mais aucune entité ne garde la trace d'un export : pas de table `export`, pas d'horodatage, pas d'empreinte. AD-13 ne parle que du rendu.

**Correctif suggéré.** Ajouter une table `export_record` (`planning_month_id`, `exported_at` en UTC, format, vues, `assignments_hash`). L'endpoint d'export l'écrit après une vérification réussie. Préciser dans AD-5 que « modifié depuis » se calcule en comparant l'empreinte des **affectations et des séances actuelles** à celle du dernier export. C'est une empreinte distincte de l'empreinte des entrées de génération. Ces données d'historique ne sont pas un statut stocké, et la règle d'AD-5 reste donc respectée.

### 3. Logo de l'établissement : stockage, sécurité et usage dans les exports (Élevée)

**UX.** Le logo est facultatif, en PNG ou SVG, de 1 Mo au plus [ASSUMPTION]. Il s'affiche avec le nom dans la barre latérale (32 px de haut au plus) et **sur les exports** Excel et PDF. Il se règle dans Établissement › Réglages, avec un enregistrement explicite.

**Spine.** L'entité `ESTABLISHMENT` existe, mais rien ne dit :
- où le logo est stocké. S'il est en fichier sur le volume, il échappe à la sauvegarde SQLite d'AD-14. S'il est en BLOB dans SQLite, la sauvegarde le couvre ;
- comment il est servi à la SPA (route `/api/establishment/logo`, protégée par AD-16) ;
- comment le **SVG** est assaini (risque XSS : scripts, références externes) avant d'être servi au navigateur ou rendu par WeasyPrint ;
- comment il entre dans l'`ExportView` (AD-13), et comment l'export Excel le gère : la prise en charge du SVG par XlsxWriter est à vérifier, sinon il faut une version matricielle.

**Correctif suggéré.** Ajouter une règle à AD-13 et AD-14 : le logo est stocké **dans SQLite** (BLOB et type MIME), pour qu'il soit sauvegardé avec le reste. À l'envoi, le serveur valide le type et la taille, assainit le SVG ou le refuse, et produit une version PNG normalisée pour les exports. L'`ExportView` porte le nom et le logo de l'établissement. Lever ou confirmer l'hypothèse sur le format et la taille.

### 4. Plannings passés recalculés après modification d'un type de cours (Élevée)

**UX.** Les mois déjà créés ne doivent pas changer quand on modifie des valeurs de l'établissement. C'est explicite pour les professeurs, et c'est implicite pour tout mois exporté, qui doit rester « Exporté » et non passer à « À revoir ».

**Spine.** Selon AD-11, les séances sont recalculées « à partir du type de cours » à chaque lecture. Selon AD-5, le statut est revérifié à chaque lecture. Si on modifie les horaires ou les jours d'un type de cours en Établissement, **tous les mois passés** voient leurs séances changer. Leurs affectations deviennent orphelines (`SEANCE_INEXISTANTE`) et leur statut passe à « À revoir ». La suppression d'une salle (AD-14) ou la correction d'un jour férié a le même effet.

**Correctif suggéré.** Dans AD-11, figer dans la **session**, à sa création, les paramètres d'horaire du type de cours : jours, heure de début, heure de fin, durée, volume. Le calcul des séances lit la session, pas le type de cours. Décider explicitement si une modification du type de cours se propage aux mois en préparation, et à eux seuls. Éventuellement, faire vérifier les mois exportés et clos sur leur état au moment de l'export.

### 5. « Des données ont changé depuis la génération (1 groupe ajouté) » (Moyenne)

**UX.** Le bandeau Attention dit **ce qui** a changé, pas seulement que quelque chose a changé.

**Spine.** AD-5 n'enregistre qu'une empreinte (hash) des entrées. Une empreinte permet de détecter un changement, pas de le décrire.

**Correctif suggéré.** Il y a deux options :
- (a) stocker avec la génération un **résumé structuré des entrées** (identifiants des groupes, des professeurs actifs, des absences, des jours fériés, et l'empreinte de chaque famille) et calculer un diff `{code, params}`, par exemple `GROUPE_AJOUTE {count: 1}` ;
- (b) faire baisser l'exigence UX à « Des données ont changé », sans détail.

À trancher et à inscrire dans AD-5.

### 6. Suivi de génération global et Toast du résultat hors de la page (Moyenne)

**UX.** On peut quitter la page du mois pendant le calcul. La liste affiche « Calcul en cours ». Un `Toast` annonce le résultat **là où se trouve l'utilisatrice** (« Planning de mars généré en 1 min 12 s »). La carte de calcul affiche le temps écoulé, y compris après un rechargement.

**Spine.** AD-7 prévoit l'état en base et l'interrogation toutes les 2 s, sans dire **qui** interroge, ni à quel niveau.

**Correctif suggéré.** Ajouter une règle à AD-7 et AD-17 :
- l'interrogation est faite par une requête TanStack Query **montée au niveau de l'application** (layout racine), sur un endpoint de la génération active, par exemple `GET /api/generation-runs/active`. Elle tourne tant qu'un run est `en_attente` ou `en_cours`, et produit le Toast au passage à un état final ;
- le `generation_run` stocke `started_at` et `finished_at` (UTC, AD-10), pour afficher le temps écoulé et la durée.

Comme une seule génération tourne pour toute l'installation, une seule requête suffit.

### 7. Limite de temps : 110 s dans la spine, 5 min dans l'UX, et délai dépassé sans solution (Moyenne)

**UX.** « Jusqu'à 2 minutes », mais aussi « Le calcul dépasse 2 minutes : la carte continue d'afficher le temps écoulé », et une limite dure de 5 minutes [ASSUMPTION] qui mène à « Le calcul n'a pas pu aboutir ».

**Spine.** AD-7 fixe une limite de 110 s pour le solveur, et AD-8 répartit ce budget entre les niveaux lexicographiques. Rien ne dit ce qui se passe si CP-SAT atteint la limite **sans solution ni preuve d'infaisabilité** (`UNKNOWN`).

**Correctif suggéré.** Aligner les deux documents. Il y a une limite du solveur de 110 s, avec le meilleur planning trouvé au-delà du premier niveau. Il y a aussi un garde-fou de processus plus long, par exemple 5 min, qui tue le processus s'il ne rend pas la main. Ajouter à AD-7 : `UNKNOWN` à la limite donne `échouée`, avec le code `DELAI_DEPASSE`, et pas `infaisable`, car aucun diagnostic n'est disponible. Mettre à jour l'hypothèse UX.

### 8. Annuler 10 s : au-delà des affectations (Moyenne)

**UX.** Un `Toast` « Annuler » de 10 s existe pour :
- les modifications d'affectation, y compris la portée « toutes les séances du groupe » ;
- la validation de **plusieurs remplacements** en une fois ;
- **chaque ligne enregistrée des tableaux de configuration** (Établissement, Configuration du mois).

**Spine.** AD-17 ne traite que l'annulation d'une modification d'affectation, par une action inverse. Trois points restent ouverts :
- (a) l'inverse d'une action groupée doit restaurer **l'état précédent de chaque séance**, y compris les verrous. Ce n'est pas une simple action symétrique ;
- (b) l'inverse passe par le vérificateur (AD-6) et peut être **refusé**, par exemple parce que les données ont changé ou qu'une génération est en cours (`GENERATION_EN_COURS`). Le cas n'est pas prévu ;
- (c) les tableaux de configuration ne sont pas couverts : il faut annuler une création, une modification ou un ajout de ligne.

**Correctif suggéré.** Étendre AD-17 :
- toute mutation annulable renvoie l'**état antérieur** des objets touchés, ou un jeton d'annulation ;
- l'annulation est une nouvelle mutation ordinaire, validée, qui peut échouer avec un `{code, params}` affiché en Toast destructif ;
- la règle vaut pour les affectations, les remplacements et les lignes de configuration. Pour les lignes, l'inverse d'une création est une suppression, et l'inverse d'une modification une réécriture des anciennes valeurs.

### 9. Session expirée : retour à la page d'origine et saisies non enregistrées (Moyenne)

**UX.** Retour à la connexion, puis à la page d'origine. Les saisies non enregistrées sont **signalées avant la déconnexion**. En cas d'erreur réseau, la saisie en cours est conservée.

**Spine.** AD-16 ne prévoit que `401 SESSION_EXPIREE`. On ne peut pas « signaler avant » si l'expiration n'est découverte qu'au moment de l'enregistrement. La durée de session, glissante ou fixe, n'est pas fixée.

**Correctif suggéré.** Compléter AD-16 et AD-17 :
- durée de session fixée et **glissante**, avec `GET /api/auth/session` qui renvoie `expires_at`, pour que la SPA prévienne avant l'échéance ;
- sur un 401 `SESSION_EXPIREE`, la SPA **ne navigue pas** si des saisies sont en cours. Elle ouvre une reconnexion en dialogue, garde les mutations en attente (état local, jamais de données serveur dans un store) et les rejoue ;
- dans les autres cas, elle redirige vers `/login?next=<chemin relatif>`. `next` n'accepte qu'un chemin interne, pour éviter toute redirection ouverte.

### 10. Statuts du mois : dérivation et invalidation (Moyenne)

**UX.** Six statuts : En préparation, Calcul en cours, Généré · conforme, À revoir, Infaisable, et la mention Exporté. Ils s'affichent dans la **liste** et dans l'en-tête. La vérification est « automatique après tout enregistrement qui touche le mois ».

**Spine.** AD-5 recalcule à chaque lecture, ce qui est cohérent. Mais il manque deux règles :
- (a) une **règle de dérivation unique**, côté serveur, qui donne le statut à partir du dernier `generation_run`, du résultat du vérificateur et du dernier `export_record`, avec un ordre de priorité. Sans elle, la SPA risque de recomposer ce statut elle-même, contre AD-1 ;
- (b) une convention d'**invalidation** TanStack Query : toute mutation qui touche un mois invalide ses clés de statut et de vérification. Sinon, le bandeau n'est pas « toujours à jour ».

Il faut aussi stocker le **diagnostic** de la dernière génération infaisable dans `generation_run`, pour que l'onglet Diagnostic survive à un rechargement. Enfin, il faut décider ce que montre « Voir le dernier planning conforme », car les affectations restantes peuvent ne plus être conformes.

**Correctif suggéré.** Ajouter à AD-5 un champ calculé `month_status` (enum et `last_export_at`) renvoyé par `GET /api/planning-months` et par le détail d'un mois. Ajouter aux conventions une table des clés de requête et des invalidations. Préciser dans AD-7 que le diagnostic est persisté avec le run.

### 11. Reprise des groupes du mois précédent (Moyenne)

**UX.** L'option « Reprendre les groupes du mois précédent » est cochée par défaut [ASSUMPTION FR-8]. Les valeurs habituelles des professeurs sont toujours recopiées.

**Spine.** Aucun cas d'usage `create_month` n'est décrit. On ne sait pas **ce qui est copié** : nom et niveau des groupes, rattachement à quelle session (correspondance par type de cours), salle du groupe et son verrou, choix de rattrapage. On ne sait pas non plus ce qui ne l'est pas : affectations, verrous professeur.

**Correctif suggéré.** Ajouter une ligne à la carte des capacités (FR-8 → `application/create_month`) et une règle courte. La copie se fait par type de cours, elle reprend nom et niveau, et elle ne reprend ni affectation ni verrou, sauf décision contraire pour la salle. La création du mois copie les valeurs habituelles vers les valeurs du mois (constat 1), et le tout se fait en une seule transaction. Ajouter aussi la contrainte d'unicité du nom de groupe **dans le mois** (et non dans la session), à porter dans le domaine puisque le groupe est rattaché à la session.

### 12. Mise en forme des minutes et locale (Moyenne)

**UX.** « mardi 2 mars », « 9 h–12 h », horloge sur 24 h, semaine commençant le lundi. Tout passe par `Intl` selon la locale, et rien n'est écrit en dur.

**Spine.** AD-9 cite `Intl` pour la SPA et `babel` pour les exports, et AD-10 fixe des minutes entières, sans fuseau. Trois points restent ouverts :
- (a) `Intl.DateTimeFormat` ne formate pas directement des minutes. La conversion en `Date` doit se faire en **UTC**, avec `timeZone: 'UTC'`, sinon le fuseau du navigateur décale l'heure ;
- (b) le format « 9 h » n'est pas la sortie standard de `fr-FR`, qui donne « 09:00 ». Il faut un motif du catalogue, partagé par la SPA et babel, pour que l'interface et les exports affichent la même chose ;
- (c) la **source de la locale** n'est pas fixée : constante `fr-FR` en V1, variable `EDT_LOCALE` ou champ de l'établissement. Il faut une seule valeur, lue par la SPA et par les exports.

**Correctif suggéré.** Ajouter à AD-9 et AD-10 un module unique de mise en forme par runtime (`app/src/lib/format.ts`, `server/.../exports/format.py`), avec la règle « minutes → Date UTC → Intl avec `timeZone: 'UTC'` ». Les motifs d'heure et de plage viennent du catalogue. La locale est une seule configuration : fixée à `fr-FR` en V1 et exposée par l'API.

### 13. Nom du fichier d'export (Faible)

**UX.** `planning-{etablissement}-{AAAA-MM}-{vue}.{xlsx|pdf}`, construit à partir de modèles traduisibles. Plusieurs vues donnent un seul fichier.

**Spine.** Rien. Trois choses manquent :
- qui construit le nom ; ce devrait être le serveur, via `Content-Disposition` ;
- comment le nom de l'établissement est transformé pour le fichier (accents, espaces, caractères interdits sous Windows), et l'encodage RFC 6266 / 5987 (`filename*=UTF-8''…`) ;
- la valeur de `{vue}` quand il y a plusieurs vues.

Côté SPA, le téléchargement passe par `fetch` avec le cookie, puis par un blob : un simple lien suffit si la route est en GET et même origine.

**Correctif suggéré.** Ajouter une ligne à AD-13 : le serveur construit le nom depuis le modèle du catalogue, transforme le nom de l'établissement en slug ASCII et renvoie `Content-Disposition` avec `filename*`. Il faut aussi fixer la valeur de `{vue}` quand il y a plusieurs vues.

### 14. Tableau virtualisé (400 à 800 lignes), accessibilité et filtre « violations seulement » (Faible)

**Couvert.** TanStack Table et Virtual sont dans la pile, les listes sont renvoyées sans pagination, et les filtres vivent dans l'URL (AD-17).

**Manques mineurs :**
- (a) l'UX exige un vrai `table` avec `aria-sort` et l'annonce du nombre de lignes. Avec la virtualisation, il faut `aria-rowcount` et `aria-rowindex`, et une convention de structure (`<table>` avec des lignes espacées, plutôt que des `div`) ;
- (b) le filtre « violations seulement » et le marquage des lignes exigent que le vérificateur renvoie chaque violation avec la **clé naturelle** des séances touchées (AD-11), par exemple `{code, params, lessons: [(group_id, date, start_minute)]}`. Ce contrat n'est pas écrit ;
- (c) le schéma des paramètres d'URL des filtres n'est pas fixé, ce qui reste acceptable.

**Correctif suggéré.** Préciser dans AD-4 la forme d'une violation avec les clés des séances. Ajouter une ligne de convention pour le tableau virtualisé accessible.

### 15. aria-live, thème clair, police (Faible)

- **aria-live** : c'est surtout une question d'écran. Seul point d'architecture : les résultats de génération arrivent n'importe où dans l'application (constat 6). Il faut donc **une seule zone `aria-live` globale**, polite et assertive, montée dans le layout racine avec les Toasts. Une ligne de convention suffit.
- **Thème clair** : la spine ne dit rien. Il suffit d'une ligne : « thème clair seul en V1, pas de variante `dark:` ni de bascule de thème », pour éviter qu'un agent ne génère les jetons sombres de shadcn.
- **Police** : couvert. La spine tranche la question de licence laissée ouverte par l'UX : Aptos n'est pas servie, Segoe UI ou system-ui sert de repli, et les PDF utilisent Inter (AD-13). À signaler à l'UX pour fermer l'hypothèse. Deux nuances :
  - les exports n'auront pas la même police que l'interface, ce qui est acceptable mais à dire ;
  - les chiffres tabulaires dépendent de la police de repli (Segoe UI ou police système), ce qu'il faut vérifier.

  L'écriture `"Aptos Display" / "Aptos"` de la convention est ambiguë. Mieux vaut reprendre les deux piles exactes de DESIGN.md.

### 16. Récupération du mot de passe et ralentissement des essais (Faible)

L'UX renvoie explicitement à l'architecture la récupération du mot de passe du compte unique, et suppose un ralentissement des essais de connexion. La spine ne prévoit que `edt create-account`.

**Correctif suggéré.** Ajouter à AD-16 la commande `edt reset-password` en CLI, sans flux par e-mail en V1, et un ralentissement des échecs de connexion : délai progressif en mémoire, ou limite dans Caddy.

## Points vérifiés et jugés couverts

- Calcul hors du serveur web, annulable, sans planning partiel, avec reprise après redémarrage : AD-7.
- Refus d'une action manuelle pendant une génération : AD-6.
- Export bloqué par le serveur en cas de violation, quel que soit l'état de l'interface : AD-5.
- Statut de conformité jamais stocké, revérifié à chaque lecture : AD-5. C'est cohérent avec la vérification automatique de FR-14.
- Raisons de refus et candidats calculés par le serveur, affichés en clair à partir de codes : AD-4 et AD-9.
- Filtres et tri dans l'URL ou dans l'état local : AD-17.
- Annulation par action inverse, sans envoi différé : AD-17, pour les affectations.
- Salle portée par le groupe (portée de groupe de la cellule Salle) : AD-11.
- Catalogue unique traduisible, paramètres nommés : AD-9.
- Heure locale de l'établissement, sans fuseau : AD-10.
- Police Aptos non servie, Inter pour les PDF : conventions et AD-13.
- Jours fériés : source, date de consultation, corrections manuelles qui gagnent, saisie manuelle si la source est injoignable : AD-12.
