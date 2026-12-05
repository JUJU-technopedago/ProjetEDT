---
title: "EXPERIENCE — emploi du temps"
name: emploi du temps
status: final
created: 2026-11-29
updated: 2026-12-05
sources:
  - ../../prds/prd-emploi-du-temps-2026-11-29/prd.md
  - ../../prds/prd-emploi-du-temps-2026-11-29/addendum.md
---

# emploi du temps : spine d'expérience

Les termes du glossaire du PRD (§3) sont repris tels quels : Responsable planning, mois de planification, session, groupe, séance, affectation, affectation verrouillée, diagnostic, rattrapage, sur-emploi et sous-emploi. Les jetons visuels (`{colors.…}`, `{typography.…}`, `{spacing.…}`) renvoient à `DESIGN.md`. Les choix non confirmés sont marqués `[ASSUMPTION]`. Ceux que Julien a validés ne portent plus de marqueur ; les hypothèses encore ouvertes sont listées en fin de document.

## Foundation

- **Forme** : une application web sur **ordinateur**, dans un navigateur récent (Chrome, Edge, Firefox), sur un écran d'au moins 1280 px de large. Il n'y a ni tablette ni mobile en V1 (PRD §5).
- **Système d'interface** : shadcn/ui sur React + Vite + TypeScript + Tailwind, à partir du modèle `app/` (validé par Julien ; versions à fixer en architecture). Les comportements par défaut de shadcn s'appliquent. Cette spine ne décrit que les écarts.
- **Identité visuelle** : `DESIGN.md`.
- **Établissement** : une installation en accueille plusieurs, isolés les uns des autres ; un compte accède à un ou plusieurs établissements (PRD §3, FR-27, FR-28). Le nom, le pays et le logo de l'établissement sont réglables (le logo est un ajout UX, absent du PRD), et aucun texte de l'interface ne mentionne une Alliance précise.
- **Langue et formats** : l'interface est en français en V1 et prête à être traduite. Voir la section Internationalisation.

## Information Architecture

L'application repose sur **deux pages de travail**, choix de Julien pour une ergonomie maximale :

1. **Établissement** : tout ce qui est stable d'un mois à l'autre, réparti en **onglets** : Réglages · Types de cours · Salles · Professeurs · Jours fériés.
2. **Mois de planification** : tout ce qui est propre au mois, réparti en **onglets** : Groupes · Professeurs du mois · Fériés et rattrapages · Planning. Les trois premiers configurent le mois (sessions et groupes ; indisponibilités, volume et absences de chaque professeur pour ce mois ; rattrapages), le dernier affiche le résultat.

Les onglets ont été préférés à une longue page en sections (choix de Julien) : un sujet par écran, et l'état de chaque onglet reste visible dans sa barre.

La barre latérale est toujours visible et ne contient que deux entrées : **Mois de planification** et **Établissement**. Au-dessus, la **marque** indique l'établissement actif ; si le compte en a plusieurs, elle ouvre un menu pour changer d'établissement. Toutes les pages d'un établissement ont leur adresse sous `/e/{id}/…`, si bien que deux onglets du navigateur peuvent rester sur deux établissements différents.

| Surface | Accès | Rôle | Exigences |
|---|---|---|---|
| Connexion | URL de l'application | Identifiant et mot de passe | FR-27 |
| Choix de l'établissement | Après la connexion, si le compte en a plusieurs et n'en a jamais choisi ; menu de la marque | Liste des établissements du compte (nom et logo) ; un clic y entre | FR-28 |
| Aucun établissement | Après la connexion, si le compte n'est rattaché à aucun | « Aucun établissement ne vous est encore ouvert. Contactez la personne qui gère l'application. » et « Se déconnecter » | FR-28 |
| Mois de planification (liste) | Barre latérale › Mois de planification, page d'accueil | Liste des mois avec leur statut, et création d'un mois | FR-8, FR-11 |
| Dialogue Créer un mois | Bouton « Créer un mois » de la liste | Choix du mois, puis des sessions | FR-8 |
| Mois : onglets de configuration | Onglets « Groupes », « Professeurs du mois », « Fériés et rattrapages » d'un mois. « Groupes » s'ouvre par défaut tant que le mois n'est pas généré, « Planning » ensuite | Groupes : sessions et groupes · Professeurs du mois : indisponibilités, volume, absences · Fériés et rattrapages : séances retirées et mode de rattrapage | FR-6 à FR-10, FR-17 |
| Mois : planning | Onglet « Planning » d'un mois, le quatrième | Tableau des séances, bandeau de conformité, panneau de charge | FR-14, FR-21 à FR-23 |
| Mois : diagnostic | Onglet « Diagnostic », qui prend la place de l'onglet Planning quand la génération est infaisable | Causes minimales et pistes de solution | FR-15, FR-16 |
| Panneau Remplacement | Lien « Proposer des remplaçants » après une absence qui touche des séances affectées | Candidats par séance et validation | FR-19, FR-20 |
| Dialogue Export | Bouton « Exporter » du planning | Format (Excel ou PDF) et vue (générale, par professeur, par salle) | FR-24 à FR-26 |
| Établissement | Barre latérale | Cinq onglets : Réglages (nom, pays, logo, seuil) · Types de cours (avec leurs horaires) · Salles · Professeurs · Jours fériés. L'onglet ouvert est conservé dans l'URL | FR-1 à FR-6 |
| Sheet Indisponibilités | Bouton « Indisponibilités » d'une ligne professeur, dans Établissement › Professeurs (valeurs habituelles) ou Mois › Professeurs du mois (valeurs du mois) | Grille de la semaine des indisponibilités récurrentes | FR-6 |
| Sheet Absences | Bouton « Absences » d'une ligne professeur, dans Établissement › Professeurs | Liste des absences (à venir d'abord, passées repliées) et « + Absence » | FR-7 |

Règles :
- **Un mois ouvert reste le contexte.** Ses quatre onglets se trouvent en haut de la page, sous l'en-tête qui porte le statut du mois et le bouton « Générer le planning », visible depuis tous les onglets. Quand la dernière génération est infaisable, l'onglet **Diagnostic** prend la place de l'onglet Planning.
- **Onglets** : chaque onglet affiche une icône d'état (voir Barre d'onglets avec état). Changer d'onglet ne perd rien : les lignes de tableau s'enregistrent quand on les quitte, et une grille non enregistrée demande confirmation.
- **Empilement** : au plus un `Sheet` à la fois. Un `Sheet` qui mène à un autre écran **remplace son contenu**, avec un bouton « Retour » ; il n'ouvre jamais un second `Sheet`. Seul un `AlertDialog` de confirmation peut s'ouvrir au-dessus d'un `Sheet`. Un `Dialog` ne s'ouvre jamais au-dessus d'un autre `Dialog`.
- **Panneau latéral et Sheet** : le panneau de charge et le panneau Remplacement sont des **panneaux latéraux non modaux** (voir `DESIGN.md › Components › Panneau latéral`). Le tableau reste utilisable à côté. Le `Sheet`, modal, est réservé à la grille des indisponibilités, à la liste des absences et aux pistes du diagnostic.
- **Valeurs habituelles et valeurs du mois** : la page Établissement porte les valeurs **habituelles** de chaque professeur (volume horaire, indisponibilités récurrentes). Les absences, elles, sont datées : saisies sur la fiche du professeur à n'importe quelles dates, elles ne sont pas recopiées et s'affichent dans chaque mois qu'elles recoupent. À la création d'un mois, elles sont recopiées dans l'onglet Professeurs du mois, où on les ajuste **pour ce mois seulement**. Le calcul (C-2, C-6) utilise les valeurs du mois. Modifier une valeur habituelle ne change pas les mois déjà créés.

**Statuts d'un mois de planification** (dans la liste et dans l'en-tête du mois) :

| Statut | Signification |
|---|---|
| En préparation | Pas encore généré |
| Calcul en cours | Une génération tourne, éventuellement en arrière-plan |
| Généré · conforme | Dernière vérification à 0 violation, export possible |
| À revoir | La vérification automatique signale au moins une violation. L'export est bloqué |
| Infaisable | La dernière génération a produit un diagnostic |
| Exporté | Un export a été fait. L'information s'ajoute aux statuts précédents, avec la date du dernier export. Si le planning change après l'export (remplacement, modification), la mention devient « Exporté le … · modifié depuis » |

Quand des données changent après la génération, voir State Patterns › Données modifiées depuis la génération.

## Voice and Tone

Des phrases courtes et factuelles, au vocabulaire du glossaire. On nomme les objets réels (groupe, jour, horaire, professeur), jamais des identifiants techniques. Les formulations restent impersonnelles ou à l'infinitif, sans tutoiement ni vouvoiement [ASSUMPTION].

| À faire | À éviter |
|---|---|
| « 0 violation · vérifié à 14 h 32 » | « Succès ! Votre planning est parfait 🎉 » |
| « Groupe C1.1, mardi 9 h–12 h : aucun professeur autorisé en C1 n'est disponible. » | « Erreur : contrainte C-3 insatisfiable (noyau #4). » |
| « Autoriser le C1 pour un autre professeur » | « Corriger » |
| « 60 h prévues, mais les horaires ne permettent que 57 h. » | « Incohérence détectée. » |
| « Impossible : Marc enseigne déjà de 9 h à 12 h ce jour-là (chevauchement). » | « Action non autorisée. » |
| « Export bloqué : 2 violations à corriger. » | Un bouton grisé sans explication |
| « Calcul en cours… 0:42 » | « Veuillez patienter » |

Les codes C-1 à C-8 n'apparaissent jamais seuls. Ils peuvent figurer entre parenthèses après une explication en clair, ou dans une infobulle « Règle ».

## Component Patterns

Comportement seulement. L'aspect est décrit dans `DESIGN.md › Components`.

### Accès et liste des mois

| Composant | Où | Règles de comportement |
|---|---|---|
| Formulaire de connexion | Connexion | Identifiant et mot de passe, bouton « Se connecter ». Erreur : « Identifiant ou mot de passe incorrect », sans préciser lequel. Les essais répétés sont ralentis [ASSUMPTION]. La récupération du mot de passe d'un compte unique est renvoyée à l'architecture. |
| Dialogue Créer un mois | Liste des mois | Choix du mois (les mois qui existent déjà sont grisés avec « Déjà créé »). Puis, pour chaque type de cours, une case « Créer une session » et sa date de début (par défaut, le premier jour prévu par ses horaires dans le mois). La date de fin se déduit de la durée de session et s'affiche en lecture seule (FR-8). L'option « Reprendre les groupes du mois précédent » est cochée par défaut quand ce mois existe [ASSUMPTION FR-8]. Les valeurs habituelles des professeurs sont toujours recopiées dans le mois. Une session porte le nom de son type de cours et du mois (« Intensif matin · mars 2027 »). |

### Onglets de configuration du mois

| Composant | Où | Règles de comportement |
|---|---|---|
| Liste des groupes | Mois › Groupes | Un tableau par session, modifiable dans la ligne : nom et niveau (FR-9). **Ajout rapide** : une rangée de boutons « + A1 », « + A2 »… « + C2 » ajoute un groupe du niveau choisi. Son **nom est proposé automatiquement** : niveau, point, numéro d'ordre dans le mois, toutes sessions confondues (A1.1, A1.2, A1.3…). Le nom reste modifiable et doit être unique dans le mois. A1.1 et A1.2 sont des noms de groupe : le niveau du groupe reste A1, et c'est lui qui compte pour les autorisations des professeurs (C-3). Supprimer un groupe déjà planifié passe par un `AlertDialog` qui indique le nombre de séances concernées. La vérification automatique se relance ensuite. |
| Tableau Professeurs du mois | Mois › Professeurs du mois | Une ligne par professeur actif, préremplie avec ses valeurs habituelles : **Ce mois-ci** (interrupteur : désactivé, le professeur n'est pas proposé ce mois-ci, par exemple s'il est absent tout le mois), **Volume du mois** (heures), **Indisponibilités du mois** (résumé et bouton « Indisponibilités »), **Heures disponibles** (calculées sur les créneaux des types de cours des sessions du mois, indisponibilités, fériés et absences déduits), **Absences** (puces des absences qui recoupent le mois, et bouton « + Absence »). Une valeur qui diffère de l'habituelle porte la marque « modifié pour ce mois », avec l'action « Reprendre l'habituel ». Une valeur habituelle modifiée après la création du mois ne change pas le mois : seul ce repère signale l'écart (« Habituel : 32 h · Reprendre l'habituel »). Si les heures disponibles sont inférieures au volume du mois, la ligne passe en Attention (« 18 h disponibles pour 20 h prévues »). |
| Saisie d'absence | `Sheet` Absences › « + Absence », ou Tableau Professeurs du mois › « + Absence » (petit `Popover` sur la ligne) ; même formulaire | Choix « Un jour » ou « Une période ». **Un jour** : une date et la case « Journée entière », cochée par défaut ; décochée, une heure de début et une heure de fin. **Une période** : une date de début et une date de fin, chacune avec sa case « Journée entière » cochée par défaut ; décochée au début, « Part à » (heure) ; décochée à la fin, « Revient à » (heure). Dates non limitées au mois. Puces : « mer. 10 mars · journée », « mer. 10 mars · 9 h–12 h », « 3–14 mars », « 3 mars 13 h – 14 mars ». L'outil ne distingue pas congé et indisponibilité ponctuelle. **Aucun champ motif** (RGPD, PRD §6). Saisie depuis le `Sheet` Absences, une absence qui touche un mois déjà généré affiche « Mars 2027 : 4 séances touchées. Proposer des remplaçants. » Si le mois est déjà généré et que des séances affectées sont touchées, un bandeau s'affiche : « 4 séances touchées. Proposer des remplaçants. » Le lien ouvre l'onglet Planning avec le panneau Remplacement (FR-7, FR-19). |
| Étape de rattrapage | Mois › Fériés et rattrapages | Pour chaque groupe qui perd des heures (FR-10), une ligne affiche les séances retirées, les heures perdues, et un choix entre **En fin de session** et **Par allongement** (FR-17). Un bouton « Appliquer à tous les groupes touchés » évite de répéter le choix. Le résultat est calculé à la volée : « Rattrapé en totalité » ou « 1 h 30 manquante ». Il n'y a pas de choix par défaut : l'étape est terminée quand chaque groupe touché a un mode. Un groupe ajouté plus tard et touché par un férié remet l'onglet à l'état « à faire ». |

### Planning

| Composant | Où | Règles de comportement |
|---|---|---|
| Tableau de planning | Mois › Planning | Une ligne par séance. Colonnes : date, jour, horaire, type de cours, groupe, niveau, professeur, salle. Le verrou s'affiche dans la cellule concernée, sans colonne dédiée. Toutes les colonnes sont triables. Le tri par défaut est la date, puis l'heure de début, puis le groupe. Barre de filtres : professeur, salle, groupe, type de cours, semaine, et « violations seulement ». Trois **vues prédéfinies** en onglets reprennent les exports : **Générale**, **Par professeur** (regroupée par professeur, avec un sous-total d'heures), **Par salle** (regroupée par salle). L'en-tête reste collant. Le défilement est virtualisé, sans pagination, pour gérer de 400 à 800 lignes environ. Les filtres sont conservés dans l'URL. |
| Cellule Professeur | Tableau de planning | Un clic ouvre une `Combobox`. Les professeurs valides pour ce créneau viennent en premier, triés comme les remplaçants (FR-19). Les professeurs invalides sont affichés grisés, avec leur raison en clair (« Non autorisé en B2 », « Absent ce jour », « Dépasserait le seuil de 2 h »), et ne peuvent pas être choisis (FR-21). Après un choix, on indique la portée : **cette séance** ou **toutes les séances du groupe sur la session** (FR-21). Le choix verrouille **le professeur** de ces séances, et seulement lui : la salle reste libre pour le recalcul, sauf si elle est verrouillée elle aussi. |
| Cellule Salle | Tableau de planning | Comme la cellule Professeur, mais la portée est **toujours le groupe entier sur la session**, à cause de C-8. Le choix verrouille **la salle** du groupe, indépendamment du professeur. Le message le dit : « La salle s'applique à toutes les séances du groupe B1.1. » Les salles occupées sont grisées, avec le créneau en conflit. |
| Indicateur de verrou | Cellules Professeur et Salle | **Le verrou porte sur un champ**, pas sur l'affectation entière : professeur (par séance ou par groupe) et salle (par groupe) se verrouillent séparément. Un clic sur le cadenas d'une cellule Professeur propose « Déverrouiller cette séance » ou « Déverrouiller le groupe ». Sur une cellule Salle, il propose « Déverrouiller la salle du groupe ». Le compteur de l'en-tête distingue les deux : « 20 professeurs verrouillés · 1 salle verrouillée », avec un filtre associé. |
| Bandeau de conformité | Haut du planning | **La vérification FR-14 est automatique** : elle se relance après tout enregistrement qui touche le mois (affectation, absence, indisponibilité, groupe, session, jour férié, type de cours, seuil). Le bandeau reflète toujours le dernier résultat de la vérification et en affiche l'heure. Avec des violations : le nombre, et le lien « Voir les violations », qui active le filtre « violations seulement ». Avec 0 violation mais des données changées : voir State Patterns › Données modifiées depuis la génération. |
| Bouton Générer | En-tête du mois, visible depuis tous ses onglets | Il reste désactivé tant qu'un onglet bloquant n'est pas terminé, avec la raison affichée (« Aucun groupe dans la session Cours du soir »). Pendant le calcul, il est remplacé par l'état de calcul (voir State Patterns). Si un planning existe déjà, une confirmation s'affiche : « Les affectations non verrouillées seront recalculées. {professeurs} professeurs et {salles} salles verrouillés seront conservés. » |
| Panneau de charge | Panneau latéral non modal, à droite du planning (ouverture par défaut : voir Responsive) | Un tableau par professeur : heures affectées, volume prévu, écart en heures et en %, marge restante avant le seuil, et badge (Sous-emploi / Conforme / Sur-emploi). Un clic sur un professeur filtre le tableau sur lui. Les valeurs se mettent à jour après chaque modification manuelle (FR-23). |
| Panneau Remplacement | Panneau latéral non modal, à droite du planning. Il remplace le panneau de charge le temps du remplacement | Une section par séance touchée. Les candidats sont triés : niveau préféré d'abord, puis charge la plus faible (FR-19). Chaque candidat affiche sa charge actuelle et sa charge après remplacement. On choisit un candidat par séance, ou bien « Appliquer le même remplaçant à toutes ». Le bouton « Valider les remplacements » applique le tout (FR-20), sans confirmation supplémentaire : le récapitulatif est déjà sous les yeux et l'action se défait avec le `Toast` « Annuler ». Sans candidat, le panneau affiche le message et les pistes de FR-16. |
| Dialogue Export | Bouton Exporter | Choix du format (Excel ou PDF) et de la vue (générale, par professeur, par salle ; plusieurs vues possibles). Pour la vue Par professeur, une liste de cases permet de choisir les professeurs (tous par défaut). Pendant l'export, le dialogue affiche « Préparation du fichier… », puis le fichier se télécharge. Si la vérification signale une violation, le bouton Exporter est désactivé et le dialogue explique pourquoi, avec un lien vers les violations (FR-26). Le fichier porte le nom de l'établissement et du mois : `planning-{etablissement}-{AAAA-MM}-{vue}.{xlsx|pdf}`. Plusieurs vues en Excel donnent un seul fichier à onglets (FR-24) ; plusieurs vues en PDF donnent un seul PDF, une vue après l'autre [ASSUMPTION]. |

### Diagnostic

| Composant | Où | Règles de comportement |
|---|---|---|
| Carte de diagnostic | Mois › Diagnostic | Une carte par cause minimale (FR-15). Elle porte le titre de la cause en clair, les éléments en cause sous forme de liens (groupe, professeur, salle, séance), puis les **pistes** en boutons secondaires (FR-16). Une piste ouvre dans un `Sheet` la ligne concernée (un professeur, un groupe, une salle), déjà positionnée sur le bon champ. Si un choix intermédiaire est nécessaire (quel professeur ?), le `Sheet` montre d'abord ce choix, puis remplace son contenu par la ligne à modifier, avec « Retour ». Rien ne s'applique automatiquement. Après une modification, le bouton « Relancer la génération » est mis en avant. Quand des affectations verrouillées sont en cause (FR-22), la carte le dit et propose « Déverrouiller ». |

### Établissement

| Composant | Où | Règles de comportement |
|---|---|---|
| Tableau des types de cours | Établissement › Types de cours | Une ligne par type de cours, modifiable dans la ligne : nom, jours (six cases du lundi au samedi), heure de début, heure de fin, durée de session, volume par groupe. Le contrôle de cohérence (FR-2) s'affiche dans une dernière colonne, en direct, sous une forme compacte du message de Voice and Tone (« 60 h prévues, horaires : 57 h »), sans empêcher l'enregistrement. |
| Tableau des salles | Établissement › Salles | Une ligne par salle, avec son nom seul (FR-1). « Ajouter une salle » ajoute une ligne en édition. `Entrée` valide et ouvre une nouvelle ligne, pour enchaîner la saisie. |
| Tableau des professeurs | Établissement › Professeurs | Une ligne par professeur, modifiable dans la ligne : nom, niveaux (sélecteur de niveaux), volume horaire habituel par mois, résumé des indisponibilités récurrentes (« Toujours disponible », ou « Indisponible : mar. 9 h–12 h », « + N » au-delà de deux plages) avec un bouton « Indisponibilités » qui ouvre la grille dans un `Sheet`, et résumé des absences (la prochaine et leur nombre) avec un bouton « Absences » qui ouvre leur liste dans un `Sheet`. Archiver se fait dans le menu de la ligne (FR-5). Une case « Afficher les archivés » les fait réapparaître. |
| Sélecteur de niveaux | Tableau des professeurs (page Établissement), dans la cellule Niveaux | Six pastilles A1 à C2. Un clic fait passer une pastille par trois états : non autorisé, **autorisé**, **autorisé et préféré** (étoile), puis revient à non autorisé. Les préférés restent donc toujours des niveaux autorisés (FR-5). Au clavier : flèches pour changer de pastille, `Espace` pour changer d'état. |
| Grille des indisponibilités récurrentes | `Sheet` ouvert depuis le tableau des professeurs (valeurs habituelles) ou le tableau Professeurs du mois (valeurs du mois) | Une grille de la semaine (lundi à samedi, pas de 30 minutes, de 7 h à 22 h). Le professeur est disponible par défaut : une cellule cochée est indisponible. Faire glisser la souris coche ou décoche une plage, selon l'état de la première cellule. Un clic agit sur une seule cellule. Les horaires fixes des types de cours actifs s'affichent en arrière-plan, comme repères. Raccourcis : « Copier le lundi sur toute la semaine », « Tout effacer ». Ouverte depuis le mois, elle propose la case « Enregistrer aussi comme indisponibilités habituelles » (décochée par défaut). Enregistrement explicite avec le bouton « Enregistrer », et avertissement si on ferme sans avoir enregistré. |
| Liste des jours fériés | Établissement › Jours fériés ; rappel en lecture dans Mois › Fériés et rattrapages | Sélecteur d'année. Chaque date indique son origine : « Source officielle » ou « Ajouté à la main », ou une mention « Corrigé ». La source et la date de consultation s'affichent au-dessus de la liste. Le bouton « Recharger depuis la source » conserve les corrections manuelles (FR-3). |
| Marque d'établissement | Barre latérale, exports | Logo facultatif (PNG ou SVG, 1 Mo au plus [ASSUMPTION]) et nom. Sans logo, seul le nom s'affiche. Les exports reprennent les deux. Le logo et le nom se règlent dans Établissement › Réglages. Avec plusieurs établissements, la marque est un bouton (chevron) qui ouvre un `DropdownMenu` : liste des établissements, l'actif coché. Changer d'établissement ouvre sa page Mois de planification. |

### Transverses

| Composant | Où | Règles de comportement |
|---|---|---|
| Barre d'onglets avec état | Onglets d'un mois ; onglets de l'Établissement au premier lancement | Un `Tabs` shadcn dont chaque onglet porte une icône d'état et un court résumé affiché sous le libellé et en texte accessible (« 2 sessions · 9 groupes »). Les onglets se remplissent dans un **ordre libre**. États d'un onglet : **à faire**, **terminé**, **attention** (non bloquant, par exemple des heures manquantes après rattrapage, ou un professeur dont les disponibilités du mois couvrent moins d'heures que son volume) et **bloquant**. Sont bloquantes pour la génération : aucune session, une session sans groupe, un groupe touché par un férié sans mode de rattrapage. Quand le bouton Générer est désactivé, sa raison nomme l'onglet à compléter, avec un lien. Au premier lancement, les onglets de l'Établissement portent les mêmes états. `Ctrl+Page suivante` et `Ctrl+Page précédente` changent d'onglet [ASSUMPTION]. |
| Suppression | Lignes des tableaux de salles, de types de cours et de groupes | Un `AlertDialog`. Si l'élément est utilisé dans un planning existant, le dialogue le précise : « Salle 3 est utilisée dans le planning de mars 2027 (24 séances). » (FR-1). Pour les professeurs, on archive au lieu de supprimer (FR-5). |

### Exports

Les exports (PDF A4 paysage, Excel) sont des surfaces à part entière, lues par les professeurs, l'accueil et la direction. Ils reprennent le nom et le logo de l'établissement, le mois, la vue, et la mention « Vérifié : 0 violation · {date} ». [NOTE FOR UX] Leur mise en page détaillée attend un exemple du planning Excel actuel (PRD §10, question 1).

## State Patterns

| État | Surface | Traitement |
|---|---|---|
| Aucun mois | Mois de planification (liste), configuration terminée | « Aucun mois de planification. Créer un mois. » |
| Premier lancement | Établissement | À l'entrée dans un établissement dont le pays n'est pas encore réglé, la page Établissement s'ouvre d'elle-même sur l'onglet Réglages (le nom est déjà saisi par l'exploitant). Les onglets Types de cours, Salles et Professeurs portent l'état « à faire ». « Créer un mois » reste désactivé tant qu'il n'existe pas au moins une salle, un type de cours et un professeur. |
| Onglet vide | Établissement (types de cours, salles, professeurs), Mois › Groupes | Une phrase dans le tableau, puis une action : « Aucune salle. Ajouter une salle. » |
| Chargement | Toutes les surfaces | `Skeleton` shadcn qui reprend la forme attendue (lignes de tableau). |
| Calcul en cours | Mois | Une carte remplace le planning, avec un indicateur indéterminé, le temps écoulé (« 0:42 »), le rappel « Jusqu'à 2 minutes » et le bouton « Annuler ». On peut quitter la page : le calcul continue, et le mois affiche le statut « Calcul en cours » dans la liste (validé par Julien ; faisabilité à confirmer en architecture). Un `Toast` annonce le résultat. |
| Échec du calcul | Mois | Erreur technique ou délai dépassé (limite dure à 5 minutes [ASSUMPTION]) : « Le calcul n'a pas pu aboutir. Réessayer. » Retour à l'onglet précédent ; le planning précédent, s'il existe, est conservé. |
| Génération réussie | Mois › Planning | Bandeau « 0 violation », panneau de charge ouvert, et `Toast` : « Planning de mars généré en 1 min 12 s. » |
| Infaisable | Mois › Diagnostic | Les cartes de diagnostic. Le planning précédent, s'il existe, reste consultable par un lien « Voir le dernier planning conforme », en lecture seule. |
| Violations détectées | Mois › Planning | Le bandeau passe en Violation, les lignes en cause sont marquées, et l'export est bloqué. |
| Données modifiées depuis la génération | Mois › Planning | La vérification automatique se relance. À 0 violation : le statut « Généré · conforme » est conservé, l'export reste possible, et le bandeau passe en variante Attention : « Des données ont changé depuis la génération (1 groupe ajouté). 0 violation. Relancer la génération pour optimiser. » Avec des violations : statut « À revoir », export bloqué. |
| Aucun résultat de filtre | Mois › Planning | « Aucune séance ne correspond aux filtres. Effacer les filtres. » Avec le seul filtre « violations seulement » : « Aucune violation. » |
| Export en cours ou échoué | Dialogue Export | En cours : le bouton affiche « Préparation du fichier… ». Échec : « Le fichier n'a pas pu être créé. Réessayer. » Le dialogue reste ouvert. |
| Identifiants incorrects | Connexion | Message sous le formulaire ; le champ mot de passe est vidé, l'identifiant conservé. |
| Source des jours fériés injoignable | Établissement › Jours fériés, Mois › Fériés et rattrapages | Bandeau Attention : « Source indisponible (dernière consultation : 12 janvier). La saisie manuelle reste possible. » (FR-3) |
| Heures manquantes après rattrapage | Mois › Fériés et rattrapages | Badge Attention sur la ligne du groupe, avec le nombre d'heures manquantes. Ce n'est pas bloquant pour la génération. |
| Modification refusée | Cellules Professeur et Salle | L'option invalide est déjà grisée avec sa raison : le refus se voit avant le clic. Si un conflit survient malgré tout côté serveur, un `Toast` en variante destructive affiche la contrainte en clair. |
| Erreur réseau ou serveur | Global | `Toast` : « Enregistrement impossible. Réessayer. » La saisie en cours est conservée. |
| Session de connexion expirée | Global | Retour à la connexion, puis retour à la page d'origine. Les saisies non enregistrées sont signalées avant la déconnexion. |
| Professeur archivé | Plannings passés | Son nom reste affiché, avec la mention « (archivé) ». Il n'est plus proposé dans les listes de choix. |

## Interaction Primitives

- **Souris d'abord, clavier complet.** L'utilisatrice travaille sur ordinateur, avec la souris, comme sous Excel. Tout reste faisable au clavier.
- **Tableau** : les flèches déplacent la cellule active, `Entrée` ouvre l'édition de la cellule Professeur ou Salle, `Échap` annule. `/` place le curseur dans la barre de filtres. `Ctrl+F` garde la recherche du navigateur.
- **Tableaux de configuration, comme dans Excel** : dans les onglets de l'Établissement et du mois, on modifie directement dans les cellules. `Tab` passe à la cellule suivante, `Entrée` valide la ligne et ouvre la suivante, `Échap` annule la ligne. Une ligne s'enregistre quand on la valide ou qu'on la quitte, avec la marque « Enregistré » sur la ligne et un `Toast` « Annuler » (10 s). Une ligne invalide reste en édition, avec l'erreur sous la cellule.
- **Enregistrement explicite** pour la grille des indisponibilités et les réglages de l'établissement (bouton « Enregistrer »). Les modifications d'affectation dans le planning s'appliquent dès qu'on les choisit et se défont avec le `Toast` « Annuler » (10 s).
- **Confirmations** seulement pour les actions irréversibles ou coûteuses : supprimer, relancer une génération sur un planning existant. Elles passent par un `AlertDialog` (voir Information Architecture › Empilement).
- **Interdit** : le glisser-déposer de séances dans le tableau en V1, les infobulles comme seul porteur d'information, le défilement horizontal du tableau à 1280 px (les colonnes sont dimensionnées pour tenir).

## Accessibility Floor

Comportement seulement. Les contrastes sont traités dans `DESIGN.md › Colors`.

- **WCAG 2.2 niveau AA** sur toutes les surfaces.
- Le **statut de conformité**, la **charge** et le **verrou** se lisent toujours sous forme de texte, en plus de la couleur et de l'icône. Ils sont annoncés aux lecteurs d'écran : « 0 violation », « Sur-emploi, 2 h au-dessus du prévu », « Affectation verrouillée ».
- Le tableau est un vrai `table` avec ses en-têtes. Le tri actif est annoncé avec `aria-sort`, et les changements de filtre annoncent le nombre de lignes (« 48 séances »).
- La **grille des indisponibilités** se manie entièrement au clavier : flèches, `Espace` pour cocher, `Maj`+flèches pour étendre la sélection. Chaque cellule est annoncée sous la forme « Mardi 9 h–9 h 30, indisponible » ou « …, disponible ».
- L'état de calcul et les résultats de génération passent par une zone `aria-live="polite"`. Les violations et les échecs passent par `assertive`.
- Ordre de tabulation égal à l'ordre de lecture. `Échap` ferme toujours le `Sheet` ou le `Dialog` du dessus, et le focus revient à l'élément déclencheur.
- Les textes de l'interface restent lisibles avec un zoom du navigateur à 200 %. À ce zoom, le défilement horizontal du tableau est toléré.

## Responsive & Platform

| Largeur | Comportement |
|---|---|
| ≥ 1440 px | Le tableau et le panneau de charge s'affichent côte à côte, panneau ouvert. |
| 1280 à 1439 px | Le panneau de charge est fermé par défaut. Ouvert, il se superpose au bord droit du tableau sans voile, et le tableau reste utilisable. |
| < 1280 px | Ce n'est pas une cible. L'application reste utilisable, avec un défilement horizontal du tableau, mais sans adaptation dédiée. |


## Internationalisation

- L'interface est en français en V1. Les heures sont toujours celles de l'établissement, sans conversion de fuseau. En français : « mardi 2 mars », « 9 h–12 h », semaine commençant le lundi, horloge sur 24 h.
- Toutes les chaînes passent par des clés de traduction, sans aucune chaîne écrite en dur, y compris les messages de diagnostic, les raisons de refus et les noms de vues. Les noms de fichiers d'export sont aussi construits à partir de modèles traduisibles.
- Les messages sont des textes traduisibles avec des paramètres nommés (`{groupe}`, `{jour}`, `{horaire}`), jamais des phrases assemblées morceau par morceau.
- Les dates, les jours de la semaine, les heures et les nombres sont mis en forme avec l'API `Intl`, selon la locale. On n'écrit jamais « lundi » ni « 9 h » en dur.
- Les mises en page prévoient des libellés jusqu'à 30 % plus longs, pour les langues plus verbeuses que le français : pas de largeur fixe sur les boutons ni sur les en-têtes de colonne.
- Le pays de l'établissement (FR-3) pilote les jours fériés, et non la langue de l'interface. Les deux réglages sont indépendants.

## Inspiration & Anti-patterns

- **Repris d'Excel** : le tableau de séances filtrable et triable, la densité et les chiffres alignés. C'est le geste que le Responsable planning connaît (décision de Julien : vue tableau plutôt qu'une grille calendrier).
- **Rejeté : une grille calendrier comme vue principale.** Avec environ 20 groupes en parallèle, une grille semaine sature. La grille ne sert qu'à saisir les indisponibilités récurrentes.
- **Rejeté : l'application automatique des solutions du diagnostic** (FR-16). L'outil propose, le Responsable planning décide.
- **Rejeté : la charte de l'Alliance française dans l'interface.** Le produit est neutre et diffusable, et chaque établissement apporte son nom et son logo.
- **Rejeté : l'animation de célébration.** La récompense est le bandeau « 0 violation », sobre.

## Key Flows

Protagoniste : **Nadia**, Responsable planning (PRD UJ-1 à UJ-3, noms repris tels quels).

### UJ-1. Nadia prépare le planning de mars

1. Fin février, Nadia se connecte. La liste des mois s'affiche, et février porte le statut « Exporté ».
2. Elle clique sur « Créer un mois », choisit mars 2027 et coche les deux types de cours : Intensif matin (début le lundi 1er mars) et Cours du soir. L'option « Reprendre les groupes du mois précédent » est cochée. L'onglet Groupes s'ouvre : les groupes de février et les valeurs habituelles des professeurs sont déjà là.
3. **Onglet Groupes** : elle ajuste deux niveaux, puis clique sur « + A1 » dans Cours du soir. Le groupe A1.3 apparaît, déjà nommé.
4. **Onglet Professeurs du mois** : dans un seul tableau, elle passe le volume de Karim de 32 h à 24 h et décale dans la grille les indisponibilités de Julie pour ce mois. Les deux lignes portent « modifié pour ce mois ». Sur la ligne de Sophie, « + Absence » : le 10 mars, journée entière.
5. **Onglet Fériés et rattrapages** : l'onglet signale « Jeudi 18 mars : férié, 9 séances retirées ». Elle choisit « Par allongement », puis « Appliquer à tous les groupes touchés », A1.3 compris. Chaque ligne affiche « Rattrapé en totalité ».
6. Les trois onglets portent une coche. Elle clique sur « Générer le planning » dans l'en-tête. L'onglet Planning s'ouvre, et la carte de calcul affiche le temps écoulé.
7. **Moment clé :** après 1 min 12 s, le tableau apparaît. Le bandeau vert affiche « 0 violation · vérifié à 14 h 32 », et le panneau de charge montre chaque professeur, presque tous « Conforme ». Le calcul est fait, et elle n'a rien à contrôler à la main.
8. Elle clique sur « Exporter », choisit « PDF · Par professeur », puis « Excel · Générale », et envoie les fichiers.

Échecs : si la génération est infaisable, voir UJ-2. Si le calcul dépasse 2 minutes, la carte continue d'afficher le temps écoulé, et « Annuler » ramène à l'onglet précédent sans perte.

### UJ-2. Nadia se heurte à une combinaison impossible

1. Dans l'onglet Groupes, Nadia clique sur « + C1 » dans la session Intensif matin : le groupe C1.1 apparaît. Elle relance la génération.
2. Le mois passe au statut « Infaisable ». L'onglet Diagnostic prend la place de l'onglet Planning et affiche une seule carte : « Groupe C1.1, mardi 9 h–12 h : aucun professeur autorisé en C1 n'est disponible. »
3. La carte propose trois pistes : « Autoriser le C1 pour un autre professeur », « Rendre un professeur disponible le mardi », « Retirer le groupe ».
4. Elle choisit la première piste. Un `Sheet` s'ouvre sur la liste des professeurs disponibles le mardi matin. Elle choisit Claire : le contenu du même `Sheet` est remplacé par la ligne de Claire, positionné sur son sélecteur de niveaux. Elle fait passer C1 à « autorisé » et enregistre.
5. Le `Sheet` se ferme, et la carte affiche « Modification faite. Relancer la génération. »
6. **Moment clé :** elle relance la génération. Le bandeau « 0 violation » apparaît, et le groupe C1.1 a Claire comme professeure. Elle a résolu le blocage sans revenir à Excel (SM-3).

Échec : la nouvelle génération est encore infaisable. Le diagnostic change et ne présente que les causes restantes.

### UJ-3. Nadia ajuste à la main, puis remplace une absente

1. La direction demande que Marc garde le groupe B1.1 du matin. Dans le planning, Nadia filtre sur le groupe B1.1, clique sur une cellule Professeur et choisit Marc. Elle choisit la portée « toutes les séances du groupe sur la session ».
2. Les cellules Professeur affichent un cadenas, l'en-tête indique « 20 professeurs verrouillés », et le panneau de charge met à jour la charge de Marc. La salle du groupe reste libre.
3. Elle relance la génération. La confirmation indique que les 20 professeurs verrouillés seront conservés. Le planning revient à « 0 violation », et Marc est toujours sur le groupe B1.1.
4. En milieu de session, elle ajoute une absence de deux jours sur la ligne de Sophie, dans l'onglet Professeurs du mois. Le bandeau « 4 séances touchées. Proposer des remplaçants. » s'affiche ; le lien ouvre le planning avec le panneau Remplacement.
5. Pour chaque séance, la liste montre les candidats. Ceux qui ont le niveau parmi leurs préférés sont en tête, chacun avec sa charge avant et après le remplacement.
6. Elle choisit « Appliquer le même remplaçant à toutes », puis « Valider les remplacements ».
7. **Moment clé :** le planning se met à jour sur ces 4 séances seulement. Le bandeau reste à « 0 violation », et toutes les autres affectations sont inchangées. Le mois affiche « Exporté le 26 février · modifié depuis ». Dans le dialogue Export, elle choisit PDF · Par professeur, coche le remplaçant et Sophie, et réexporte.

Échec : pour une séance, il n'y a aucun candidat. La section affiche « Aucun remplaçant possible » et les pistes de FR-16, par exemple relever le seuil de dépassement ou autoriser un niveau.

### Flux 4. Premier lancement

*Ajout UX validé par Julien, absent du PRD.*

1. Première entrée dans l'établissement (créé par l'exploitant, avec son nom ; pays pas encore réglé) : la page Établissement s'ouvre sur l'onglet Réglages ; les autres onglets portent l'état « à faire ».
2. **Onglet Réglages** : elle vérifie le nom, choisit le pays (France), ajoute le logo et laisse le seuil de dépassement à 0 %.
3. **Onglet Jours fériés** : la liste de l'année se charge automatiquement, avec « Source : calendrier.api.gouv.fr, consulté le 29 novembre 2026 ». Elle ajoute la fermeture de l'Alliance entre Noël et le jour de l'an.
4. **Onglet Types de cours** : une ligne par type, avec ses horaires ; pour Intensif matin, la colonne de cohérence affiche « 60 h prévues, horaires : 57 h », et elle corrige la durée. **Onglet Salles** : elle tape « Salle 1 », `Entrée`, « Salle 2 », `Entrée`…
5. **Onglet Professeurs** : une ligne par professeur, avec le nom, les niveaux (un clic pour autoriser, un second pour préférer), le volume habituel, puis les indisponibilités récurrentes sur la grille et les absences déjà connues (congés).
6. **Moment clé :** tous les onglets portent une coche, et « Créer un mois » devient actif. Elle enchaîne sur UJ-1.

## Mockups

Les spines font référence et priment sur les maquettes en cas de divergence.

- [`mockups/key-planning.html`](mockups/key-planning.html) : Mois › Planning, en deux états. Génération réussie (bandeau « 0 violation », vues prédéfinies, filtres, professeur verrouillé, panneau de charge ouvert à 1440 px) et violation détectée (bandeau rouge, ligne marquée, export bloqué). Illustre Component Patterns (tableau, cellules, verrou, bandeau, panneau de charge) et UJ-1 étape 7, UJ-3 étapes 1 à 3.
- [`mockups/key-etablissement.html`](mockups/key-etablissement.html) : page Établissement en onglets. Onglets Types de cours et Professeurs (tableaux modifiables ; sélecteur de niveaux, volume et disponibilités habituels), et le `Sheet` de la grille de disponibilités. *Maquette antérieure au 2026-12-05 : la grille y montre des disponibilités ; la règle est désormais la grille des indisponibilités et le `Sheet` Absences.* Illustre le flux 4.
- [`mockups/key-mois-configuration.html`](mockups/key-mois-configuration.html) : un mois en onglets avec leurs états. Onglet Groupes (ajout rapide, noms automatiques), onglet Professeurs du mois (valeurs modifiées pour le mois, alerte d'heures disponibles), onglet Fériés et rattrapages. Illustre UJ-1 étapes 2 à 6.
- [`mockups/key-diagnostic.html`](mockups/key-diagnostic.html) : Mois › Diagnostic. La carte de cause avec ses trois pistes, puis le `Sheet` ouvert par une piste, sur la ligne de Claire. Illustre la carte de diagnostic, le sélecteur de niveaux et UJ-2 étapes 2 à 5.

## Hypothèses encore ouvertes

| Hypothèse | Où |
|---|---|
| Palette (sarcelle et couleurs d'état), thème clair seul | `DESIGN.md › Colors` |
| Licence web et chiffres tabulaires d'Aptos | `DESIGN.md › Typography` |
| Ton impersonnel, sans tutoiement ni vouvoiement | Voice and Tone |
| Reprise des groupes du mois précédent cochée par défaut | Dialogue Créer un mois |
| Raccourcis clavier `Ctrl+Page suivante/précédente` pour les onglets | Barre d'onglets avec état |
| Numérotation automatique des groupes par niveau sur tout le mois (A1.1, A1.2…) | Liste des groupes |
| Plusieurs vues PDF dans un seul fichier | Dialogue Export |
| Limite dure du calcul à 5 minutes | State Patterns |
| Ralentissement des essais de connexion ; format et poids du logo | Formulaire de connexion, Marque d'établissement |
| Mise en page détaillée des exports, en attente d'un exemple Excel | Component Patterns › Exports |
