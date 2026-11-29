---
title: "Revue adversariale — Architecture Spine emploi du temps"
target: ../ARCHITECTURE-SPINE.md
created: 2026-11-29
method: "paires d'unités conformes à tous les AD mais incompatibles entre elles"
---

# Revue adversariale de la spine d'architecture

## Verdict

La spine fixe bien les frontières techniques (hexagonal, contrat généré, vérificateur unique, deux chemins d'écriture), mais elle laisse **non définies plusieurs sémantiques de domaine que tous les agents partagent** : identité d'une séance quand les horaires bougent, propriétaire de la salle d'un groupe, contenu de l'empreinte, formule unique de la charge, rattachement session/mois, et registre des codes. Deux agents qui respectent chaque AD à la lettre peuvent livrer des unités qui ne s'emboîtent pas. Six trous sont **bloquants** avant le découpage en stories.

Légende de gravité : **Bloquant** (incompatibilité certaine ou risque sur la NFR exactitude), **Majeur** (divergence probable, coûteuse à corriger), **Mineur** (ambiguïté locale).

## Synthèse des trous

| # | Trou | Gravité | AD touché(s) | Règle proposée (résumé) |
| --- | --- | --- | --- | --- |
| T-1 | Clé naturelle `(group_id, date, start_minute)` instable | Bloquant | AD-11 | Horaires copiés dans la session ; allongement uniquement en fin ; réapplication explicite avec remappage |
| T-2 | Salle du groupe : deux propriétaires, troisième chemin d'écriture | Bloquant | AD-6, AD-11 | Table `group_room_assignment` déclarée « table d'affectation » ; `class_group` CRUD sans `room_id` |
| T-3 | « Verrouillé » : trois sens possibles | Majeur | AD-6, AD-8, AD-11 | Verrou = drapeau par ligne seulement ; « verrouiller le groupe » = écriture en masse ; pas d'héritage |
| T-4 | Contenu de l'empreinte non fixé | Bloquant | AD-5, AD-7 | `domain/fingerprint` unique, JSON canonique d'une projection définie, sans affectations ni libellés |
| T-5 | Charge calculée en 4 endroits, arrondis et frontières non fixés | Bloquant | AD-4, AD-8 | `domain/workload.assigned_minutes` unique, arithmétique entière, test d'égalité solveur/vérificateur |
| T-6 | Session qui déborde du mois ; unité de la durée de session | Bloquant | AD-10, AD-11 | Session rattachée à un mois, bornée dedans, durée en jours, refus `SESSION_HORS_MOIS` |
| T-7 | Jours fériés effectifs : quel pays, quelle année, et « pas encore chargés » | Bloquant | AD-12 | Fonction unique `effective_holidays(month)` ; génération refusée si `(pays, année)` non chargé ni marqué manuel |
| T-8 | Sortie du solveur jamais revérifiée avant écriture | Majeur | AD-4, AD-5, AD-6 | Le cas d'usage génère → vérifie → écrit ; sinon `échouée` / `SOLVEUR_INCOHERENT` |
| T-9 | Tableau SPA vs `ExportView` : deux projections | Majeur | AD-1, AD-13 | Une seule projection `PlanningView` servie par `GET /board` ; `ExportView` = `PlanningView` + mention |
| T-10 | Codes d'erreur : doublons, synonymes, `params` divergents | Majeur | AD-9 | Registre `domain/codes.py` avec schéma de `params`, liste fermée des codes de contrainte, test CI ↔ `fr.json` |
| T-11 | Affectations orphelines verrouillées et séances non affectées | Majeur | AD-6, AD-11 | Codes `SEANCE_INEXISTANTE` / `SEANCE_NON_AFFECTEE` ; génération purge les orphelines non verrouillées, refuse sur orphelines verrouillées |
| T-12 | Suppressions en cascade = chemins d'écriture cachés | Majeur | AD-6, AD-14 | Liste explicite des `ON DELETE` ; aucune cascade vers les tables d'affectation |
| T-13 | Annulation (Toast) : l'action inverse reverrouille | Majeur | AD-17, AD-6 | Endpoint `restore` qui rétablit l'état exact (prof, verrou) via le vérificateur |
| T-14 | Rattrapage : choix par groupe ou par séance perdue | Majeur | AD-11 | `makeup_choice` clé `(group_id, lost_date, lost_start_minute)` |
| T-15 | Données de configuration modifiées pendant une génération | Majeur | AD-6, AD-7 | Mutations structurelles du mois refusées `GENERATION_EN_COURS` ; écriture finale tolérante |
| T-16 | Professeur archivé dans un planning existant | Mineur | AD-14 | Code `PROFESSEUR_ARCHIVE`, définition de « planning passé » |
| T-17 | Seuils de la charge : « conforme » non défini | Mineur | FR-23 | Bandes définies en minutes entières (à valider PM) |

---

## Les paires incompatibles

Chaque paire décrit deux unités d'un niveau plus bas (epics ou stories) codées par deux agents différents. Chacune respecte tous les AD, mais elles ne s'emboîtent pas.

### T-1 — Clé naturelle de la séance quand l'horaire change ou qu'une séance est allongée [Bloquant]

**Unité A — story FR-2 « Modifier un type de cours ».** L'agent permet de passer l'horaire de « 9 h–12 h » à « 9 h 30–12 h 30 ». AD-11 dit que les séances sont recalculées par fonction pure : la story n'a rien à migrer, et elle est conforme.

**Unité B — story FR-21 « Modifier et verrouiller ».** Elle stocke les affectations sous `(group_id, date, start_minute=540)`, comme le demande AD-11.

**Conflit.** Après la modification A, toutes les séances ont `start_minute=570`. Toutes les affectations du mois, verrouillées comprises, deviennent orphelines (`SEANCE_INEXISTANTE`) : le planning est perdu sans avertissement. Le même trou existe en trois variantes :
- **Allongement en tête.** Un agent `domain/lessons` répartit l'allongement avant la séance (par exemple 18 h 30 au lieu de 19 h pour un cours du soir). AD-11 et le Deferred (« algorithme interne ») l'autorisent. La clé change donc dès qu'on choisit un rattrapage.
- **Correction d'un jour férié.** Retirer un jour férié fait réapparaître une séance sans affectation. Ajouter un jour férié rend des affectations orphelines.
- **Type de cours partagé.** Un même type de cours sert à plusieurs mois. Modifier l'horaire pour avril casse mars, qui a déjà été exporté.

**Règle proposée (AD-11 resserré).**
1. À la création d'une session, ses horaires (`weekdays`, `start_minute`, `end_minute`), son `planned_minutes` par groupe et sa durée sont **copiés dans la session**. Modifier un type de cours ne modifie jamais une session existante.
2. Un cas d'usage explicite, `reapply-course-type`, met à jour les horaires d'une session. Il remappe les affectations par `(group_id, date, rang de la séance dans la journée)` et passe par le chemin « action manuelle validée » d'AD-6. Il est refusé si le mois est en génération.
3. L'allongement s'ajoute **uniquement en fin de séance** : `start_minute` ne change jamais à cause d'un rattrapage.
4. La clé `(group_id, date, start_minute)` est conservée, mais `start_minute` désigne toujours l'heure de début **issue des horaires de la session**, avant tout rattrapage.

### T-2 — Salle du groupe : deux propriétaires et un troisième chemin d'écriture [Bloquant]

**Unité A — story FR-9 « Gérer les groupes ».** L'agent expose `PATCH /api/groups/{id}` avec `name`, `level` et `room_id`, puisque l'ER place la salle sur `CLASS_GROUP`. La table `class_group` n'est pas une « table d'affectation » au sens d'AD-6. La story est donc conforme sans appeler le vérificateur.

**Unité B — epic génération.** AD-6 dit que la génération remplace les affectations non verrouillées. L'agent écrit donc le professeur par séance, mais il écrit aussi `class_group.room_id`, puisqu'il faut bien poser la salle quelque part.

**Conflits.**
- La salle a deux écrivains (CRUD des groupes, génération), et le CRUD contourne le vérificateur. Un `PATCH room_id` crée une violation C-4 que personne ne refuse, contrairement à FR-21.
- « Un seul verrou » pour la salle (AD-11) : sur quelle table ? Si c'est un booléen `class_group.room_locked`, la génération doit lire `class_group` pour savoir si elle peut l'écraser. Elle écrit alors dans une table qu'AD-6 ne protège pas.
- FR-21 « changer la salle **d'une séance** » : un agent le refuse, un autre change la salle du groupe entier sans prévenir (ce qui revérifie C-4 sur toutes les séances).

**Règle proposée (AD-6 et AD-11 resserrés).**
1. Créer une table `group_room_assignment(group_id PK, room_id, locked)`. Les **tables d'affectation** au sens d'AD-6 sont exactement `lesson_assignment` (professeur par séance) et `group_room_assignment` (salle par groupe).
2. Le CRUD de `class_group` n'expose ni n'accepte jamais `room_id`.
3. Changer la salle depuis une séance est une action **sur le groupe** : `PUT /api/groups/{id}/room`. L'interface l'annonce (« s'applique aux N séances du groupe »), et le vérificateur contrôle C-4 sur toutes les séances du groupe.
4. Dans le `ProblemSnapshot`, la salle verrouillée d'un groupe est une égalité fixée, comme les verrous de professeur.

### T-3 — Que veut dire « verrouillé » ? [Majeur]

**Unité A — story « verrouiller tout un groupe » (FR-21, hypothèse).** L'agent ajoute `class_group.teacher_locked = true` : c'est un seul drapeau, simple, conforme.

**Unité B — epic génération.** Elle ne lit que `lesson_assignment.locked` (« ne touche jamais une affectation verrouillée »).

**Conflits.**
- B écrase les séances d'un groupe que A croyait verrouillé.
- Une séance ajoutée ensuite par rattrapage hérite-t-elle du verrou de groupe ? Selon A, oui ; selon B, il n'y a pas de ligne.
- Le verrou de salle porte sur le groupe, le verrou de professeur sur la séance (voir T-2). Pour un même geste « verrouiller », l'interface affiche deux portées différentes.
- Un remplacement (FR-20) verrouille-t-il ? FR-21 dit que toute modification manuelle verrouille, mais un remplacement est-il une modification ? Un agent verrouille, l'autre non. Or la génération suivante écrase un remplacement non verrouillé.

**Règle proposée (nouvel AD « Sémantique du verrou »).**
1. Un verrou est **uniquement** le booléen `locked` d'une ligne d'une table d'affectation. Il n'existe aucun drapeau de verrou sur `class_group`, `session` ou `teacher`.
2. « Verrouiller le groupe » est un cas d'usage qui pose `locked=true` sur toutes les lignes **existantes** du groupe, salle comprise. Les séances créées plus tard ne sont pas verrouillées.
3. Toute écriture manuelle (modification, remplacement, restauration) pose `locked=true`, sauf l'action explicite de déverrouillage.
4. Une ligne verrouillée ne peut jamais avoir `teacher_id` nul.

### T-4 — Contenu exact de l'empreinte d'entrée [Bloquant]

**Unité A — epic génération.** L'agent calcule `sha256(pickle(snapshot))` à la fin du run. Le snapshot contient les verrous et les noms des professeurs, avec des listes dans l'ordre de la requête SQL.

**Unité B — story « bandeau Données modifiées ».** L'agent recalcule une empreinte à partir d'un `json.dumps` des tables de configuration, sans les verrous.

**Conflits.**
- Les deux empreintes ne sont jamais égales : le bandeau s'affiche en permanence.
- Si on les aligne sur le snapshot complet, chaque verrouillage manuel affiche « Données modifiées », ce qui est faux : ce sont des modifications du planning, pas de ses entrées.
- Renommer un professeur (sans effet sur le calcul) déclenche le bandeau.
- Un ordre de lignes SQL non déterministe fait varier l'empreinte sans aucune modification.

**Règle proposée (AD-5 resserré).**
1. Une seule fonction pure, `domain/fingerprint.compute(inputs) -> str`, est utilisée au moment de la génération et à chaque lecture du statut.
2. Elle porte sur une projection `FingerprintInputs` construite par **le même builder** que le `ProblemSnapshot`. Cette projection contient : le seuil ; pour chaque professeur non archivé, son `id`, ses niveaux autorisés et préférés, ses disponibilités, ses absences du mois et son `planned_minutes` ; les salles (`id`) ; les sessions du mois (horaires copiés, dates) ; les groupes (`id`, `level`) ; les jours fériés effectifs du mois ; les choix de rattrapage.
3. Elle **exclut** : les noms et libellés, les horodatages, la source et la date de consultation des jours fériés, et toutes les tables d'affectation, verrous compris.
4. Format : JSON canonique (clés triées, listes triées par `id` puis par date, entiers uniquement, UTF-8, sans espaces), puis SHA-256 en hexadécimal. L'empreinte est préfixée par une version (`v1:`) pour qu'une évolution du format ne passe pas pour une modification des données.
5. L'empreinte comparée est celle du **dernier run `réussie`** du mois.

### T-5 — Qui calcule la charge ? [Bloquant]

**Unités.** Quatre agents écrivent chacun la somme des minutes d'un professeur :
- `domain/workload` pour l'affichage (FR-23) ;
- le vérificateur pour C-6 ;
- le modèle CP-SAT pour C-6 et P-4 ;
- les candidats au remplacement (FR-19).

Tous sont conformes : AD-4 ne couvre que C-1..C-8, et la Map rattache FR-23 à `domain/workload` sans dire que C-6 l'utilise.

**Conflits.**
- **Séance allongée :** un agent compte 180 min, un autre 210 min.
- **Séances perdues un jour férié :** comptées ou non dans le « prévu ».
- **Arrondi du plafond :** `planned × (1 + pct)` en flottant. Le solveur arrondit vers le bas, le vérificateur compare en flottant. Le vérificateur accepte alors 1 minute que le solveur refusait, ou l'inverse.
- **Candidats :** l'un calcule « charge après remplacement » en ajoutant les minutes de la séance, l'autre oublie de retirer cette séance du professeur absent.
- **Unité du seuil :** `overtime_threshold_pct` est-il un entier (10) ou un ratio (0.1) ?

**Règle proposée (nouvel AD « Charge »).**
1. `domain/workload.assigned_minutes(teacher_id, month_view) -> int` est l'unique définition de la charge. Elle somme la durée **effective** (allongement compris) des séances existantes affectées au professeur sur le mois. Le vérificateur (C-6), les candidats (FR-19), le tableau, `ExportView` et les tests du solveur l'appellent tous.
2. `overtime_threshold_pct` est un **entier de 0 à 100**. Le plafond se teste en arithmétique entière : `assigned_minutes * 100 <= planned_minutes * (100 + pct)`. Le solveur encode exactement cette inégalité.
3. Candidat au remplacement : on calcule `assigned_minutes` sur l'état hypothétique où la séance est réaffectée, avec la même fonction.
4. Un test d'architecture vérifie que, sur le jeu de référence, la charge calculée depuis la solution CP-SAT est égale à `assigned_minutes` pour chaque professeur.

### T-6 — Mois de planification et sessions qui débordent [Bloquant]

**Unité A — story FR-8 « Créer une session ».** L'agent calcule `end = start + durée` (en semaines) et rattache la session au mois de `start`. Une session du soir commencée le 15 mars se termine le 12 avril. C'est conforme : aucun AD ne borne la session.

**Unité B — epic génération.** Le snapshot contient « les séances du mois ». L'agent filtre `date` dans `AAAA-MM`.

**Conflits.**
- Les séances d'avril ne sont jamais planifiées en mars. En avril, la session n'appartient pas au mois (selon l'ER, une session a un seul mois) : ces séances ne sont jamais planifiées du tout, et C-5 n'est violée nulle part, car aucun mois ne les voit.
- C-6 est mensuel : une session à cheval sur deux mois répartit-elle son volume ?
- L'unité de la durée de session (jours, semaines, nombre de séances) n'est pas fixée. Le contrôle FR-2 (« 60 h prévues, 57 h possibles ») donne alors des résultats différents selon les agents.
- Le rattrapage en fin de session « reste dans le mois », mais comment, si la session déborde déjà ?

**Règle proposée (nouvel AD « Rattachement au mois »).**
1. `session.planning_month_id` est obligatoire. Les dates `start_date` et `end_date` sont toutes deux comprises dans ce mois civil.
2. La durée de session est un nombre de **jours calendaires** : `end_date = start_date + duration_days - 1`. Si cette date dépasse la fin du mois, la création est refusée (`422 SESSION_HORS_MOIS {session_start, end_date, month}`), sans troncature silencieuse.
3. Le contrôle FR-2 se fait sans jours fériés, sur `duration_days` à partir d'un lundi de référence. Le contrôle avec jours fériés est l'avertissement `HEURES_MANQUANTES` de FR-17.
4. Le périmètre d'une génération et de C-6 est exactement l'ensemble des séances des sessions dont `planning_month_id` est ce mois.

### T-7 — Jours fériés effectifs : quel pays, quelle année ? [Bloquant]

**Unité A — story FR-3 « Charger les jours fériés ».** Le chargement se fait « sur demande » quand l'utilisateur ouvre l'écran des jours fériés. Les corrections sont stockées par date.

**Unité B — `domain/lessons` et génération.** Il est interdit d'appeler le réseau (AD-12). L'agent lit donc les jours fériés stockés pour `(pays, année)`. S'il n'y a aucune ligne, il obtient un ensemble vide.

**Conflits.**
- Si l'utilisateur n'a jamais ouvert l'écran, la génération de mars planifie le lundi de Pâques, et le vérificateur ne voit rien : ses jours fériés sont vides aussi. Cela viole directement la NFR exactitude.
- **Changement du pays de l'établissement :** les corrections enregistrées « par date » s'appliquent-elles encore ? Un agent les garde, un autre les filtre par pays.
- **« Modifier » un jour férié** (AD-12) : un jour férié n'a qu'une date. Un agent stocke `old_date → new_date`, un autre « supprimer + ajouter ».
- **Source injoignable :** l'utilisateur saisit à la main. Est-ce une correction ou une source vide ?

**Règle proposée (AD-12 resserré).**
1. Une seule fonction pure, `domain/holidays.effective(country, dates_range, source_entries, overrides) -> set[date]`, est appelée par `domain/lessons`, le vérificateur et l'empreinte. Le pays est celui de l'établissement **au moment du calcul**.
2. `holiday_override(date PK, kind: add|remove, label)` n'est **pas** lié à un pays : c'est une décision locale de l'Alliance. « Modifier » se traduit par `remove` de l'ancienne date et `add` de la nouvelle.
3. Une table `holiday_load(country, year, status: loaded|unreachable_manual, source, fetched_at)` enregistre chaque chargement. La création d'une session et la génération déclenchent le chargement si `(pays, année)` manque, **en dehors** du calcul. Si le chargement échoue, la génération est refusée (`422 JOURS_FERIES_NON_CHARGES {country, year}`) jusqu'à un nouveau chargement réussi ou jusqu'à ce que l'utilisateur confirme explicitement « saisie manuelle » (`unreachable_manual`).

### T-8 — La sortie du solveur n'est jamais revérifiée avant écriture [Majeur]

**Unité A — `adapters/solver`.** Il encode C-1..C-8 dans CP-SAT. Une erreur de modélisation, par exemple sur la borne d'un intervalle de C-1, laisse passer un chevauchement de séances contiguës.

**Unité B — `application/generate`.** Il écrit la solution dans la transaction d'AD-6, puis passe le run à `réussie`.

**Conflit.** AD-5 revérifie à la lecture, si bien que la violation finit par s'afficher. Mais le planning non verrouillé précédent, qui était conforme, a été écrasé par un planning non conforme, et le run dit `réussie`. AD-6 n'oblige à vérifier avant d'écrire que pour les actions manuelles.

**Règle proposée (AD-6 resserré).** Fin d'une génération = `solution → vérificateur(snapshot + solution)`. Si une violation est trouvée, le run passe à `échouée`, avec la cause `SOLVEUR_INCOHERENT {details: violations}`, et rien n'est écrit. Seule une solution vérifiée sans violation est écrite. Le vérificateur fait foi sur la convention des bornes : `[start, end)` semi-ouvert, en minutes.

### T-9 — Tableau de la SPA et ExportView : deux projections [Majeur]

**Unité A — epic `features/planning` (SPA).** Elle lit `GET /api/assignments?month=` et `GET /api/sessions`, puis reconstruit la grille jours × créneaux à partir des horaires du type de cours. Ce n'est qu'un affichage (AD-1) et il passe par le contrat (AD-3).

**Unité B — `domain/ExportView`.** Elle construit les séances avec `domain/lessons`, rattrapages compris.

**Conflits.**
- La SPA ne voit ni les séances ajoutées, ni les allongements, ni les séances non affectées. Elle recalcule les séances côté client, ce qui crée un second moteur de séances que l'esprit d'AD-1 interdit, mais pas sa lettre.
- Le tableau et l'Excel montrent des séances différentes.
- L'ordre, le nom d'un professeur archivé et l'affichage d'une séance sans professeur divergent.

**Règle proposée (AD-13 étendu en « modèle de vue unique »).**
1. Le domaine construit une seule projection, `PlanningView(month)` : les séances calculées avec leur durée effective, le professeur, la salle du groupe, les drapeaux `locked`, les violations `{code, params}` par séance, la charge par professeur (T-5) et l'état de l'empreinte.
2. `GET /api/planning-months/{id}/board` renvoie cette projection. La SPA ne calcule jamais de séance.
3. `ExportView = PlanningView` filtrée par vue (générale, par professeur, par salle), plus la mention de vérification. Le filtrage est le seul code propre à l'export.

### T-10 — Codes d'erreur nommés en double [Majeur]

**Unités.** Le vérificateur émet `C4_SALLE_CHEVAUCHEMENT`. Le diagnostic du solveur nomme ses littéraux `(code_contrainte, entité)` avec `ROOM_OVERLAP`. Le refus FR-21 renvoie `CONTRAINTE_VIOLEE {constraint: "C-4"}`. Les candidats grisés renvoient `PROF_OCCUPE`. Chaque code est en MAJUSCULES_SNAKE avec des `params` bruts : tous sont conformes à AD-9.

**Conflits.**
- Il y a quatre codes pour une seule règle, et donc quatre libellés dans `fr.json`.
- Les `params` portent des noms différents : `teacher_id` ou `teacherId`, `minute` ou `start_minute`.
- Plusieurs stories ajoutent des clés à `fr.json` en parallèle : collisions et conflits de fusion.
- `GENERATION_EN_COURS` est en `409`, mais un agent renvoie un `422` pour une génération lancée alors qu'une autre tourne.
- L'export refusé n'a pas de code nommé.

**Règle proposée (AD-9 resserré).**
1. Un registre unique, `server/src/edt/domain/codes.py`, est un `Enum` dont chaque membre déclare son schéma de `params`. C'est la seule source des codes. Un test CI vérifie l'égalité entre les clés du registre et celles de `i18n/fr.json`.
2. Les codes de contrainte forment une liste fermée, partagée par le vérificateur, le diagnostic, les refus et les raisons des candidats : `C1_PROF_CHEVAUCHEMENT`, `C2_PROF_INDISPONIBLE`, `C2_PROF_ABSENT`, `C3_NIVEAU_NON_AUTORISE`, `C4_SALLE_CHEVAUCHEMENT`, `C5_SEANCE_NON_AFFECTEE`, `C6_PLAFOND_DEPASSE`, `C7_ALLONGEMENT_EXCESSIF`, `C8_SALLE_DIFFERENTE`. Les littéraux d'hypothèse d'AD-8 utilisent ces mêmes codes.
3. Les `params` ont des noms canoniques : `teacher_id`, `room_id`, `group_id`, `date`, `start_minute`, `end_minute`, `minutes`.
4. Le statut HTTP est fixé par code : tout conflit de génération (manuel ou nouvelle génération) est un `409 GENERATION_EN_COURS`, et un export refusé est un `422 EXPORT_NON_CONFORME` avec les violations dans `details`.

### T-11 — Orphelines verrouillées et séances qui réapparaissent [Majeur]

**Unité A — génération (AD-6).** Elle « ne touche jamais une affectation verrouillée ». Une affectation verrouillée dont la séance a disparu (jour férié ajouté) reste donc en place, et le snapshot l'impose comme égalité sur une séance inexistante.

**Unité B — vérificateur (AD-11).** Il signale `SEANCE_INEXISTANTE`, ce qui bloque l'export.

**Conflits.**
- Selon les agents, le solveur plante sur la séance inexistante ou l'ignore.
- La violation est permanente, car aucun cas d'usage ne supprime une affectation : « déverrouiller » ne fait que poser `locked=false`.
- Une séance qui réapparaît n'a aucune ligne. C-5 doit le signaler, mais aucun code ne le prévoit.

**Règle proposée.** Le snapshot exclut les orphelines. La transaction de génération supprime les orphelines **non verrouillées** du mois. Si des orphelines **verrouillées** existent, la génération est refusée avant de démarrer (`422 SEANCE_INEXISTANTE`, avec la liste dans `details`). Le cas d'usage `unlock` appliqué à une orpheline la supprime, en passant par le chemin manuel d'AD-6. Une séance sans ligne produit `C5_SEANCE_NON_AFFECTEE`.

### T-12 — Suppressions en cascade : chemins d'écriture cachés [Majeur]

**Unités.** FR-9 « supprimer un groupe » est déclaré avec `ON DELETE CASCADE` vers `lesson_assignment`. FR-1 « supprimer une salle » utilise `ON DELETE SET NULL` sur la salle du groupe. FR-5 archive le professeur. Chacune respecte AD-14.

**Conflit.** Ces cascades écrivent dans les tables d'affectation hors des deux chemins d'AD-6. Pendant une génération, elles provoquent une violation de clé étrangère à l'écriture finale : le run passe à `échouée`, au lieu d'un refus propre.

**Règle proposée (AD-14 complété).** La spine donne la liste des comportements `ON DELETE` :
- groupe → affectations : `CASCADE`, autorisé seulement via le cas d'usage « supprimer le groupe », qui est un chemin manuel d'AD-6 et est refusé pendant la génération du mois ;
- salle → `group_room_assignment` : `RESTRICT`. Le cas d'usage confirmé (FR-1) supprime d'abord les lignes, puis la salle, et le vérificateur signale ensuite `C5_SEANCE_NON_AFFECTEE` ;
- professeur : jamais supprimé.

### T-13 — Annulation (Toast) : l'action inverse reverrouille [Majeur]

**Unité A — SPA (AD-17).** L'annulation appelle l'action inverse, c'est-à-dire `PUT assignment {teacher_id: ancien}`.

**Unité B — cas d'usage « modifier » (FR-21).** Toute modification manuelle verrouille.

**Conflit.** Annuler la modification d'une affectation qui n'était pas verrouillée la laisse verrouillée : l'état n'est pas restauré. Par ailleurs, si un autre changement est intervenu entre-temps, l'inverse peut être refusé par le vérificateur.

**Règle proposée.** Chaque mutation renvoie l'état antérieur de la ligne (`previous: {teacher_id, locked}`). L'annulation appelle `POST .../restore` avec cet état. Ce cas d'usage passe par le vérificateur et rétablit **exactement** `teacher_id` et `locked`. En cas de refus, il renvoie le code habituel, que le Toast affiche.

### T-14 — Rattrapage : choix par groupe ou par séance perdue [Majeur]

**Unités.** L'ER dit `CLASS_GROUP ||--o{ MAKEUP_CHOICE`. Un agent stocke un mode par groupe. L'autre stocke un mode par jour férié, puisque FR-17 parle des séances perdues.

**Conflit.** Un groupe qui perd deux séances (le 1er et le 8 mai) ne peut pas combiner « fin de session » et « allongement ». Les deux agents produisent des séances différentes, et donc des clés et des empreintes différentes.

**Règle proposée.** `makeup_choice(group_id, lost_date, lost_start_minute, mode)`, avec la clé de la séance perdue. Le calcul est déterministe : les choix sont triés par date perdue. Le placement « en fin de session » se fait dans cet ordre, et l'allongement suit le tri semaine d'abord, puis la date.

### T-15 — Modifications pendant une génération [Majeur]

**Unités.** AD-6 refuse les actions manuelles **sur les affectations** pendant la génération. La story FR-9 supprime un groupe, ou la story FR-8 modifie une session, pendant le calcul. Les deux sont conformes.

**Conflit.** Le snapshot contient le groupe supprimé, et l'écriture finale échoue sur la clé étrangère (voir T-12). Une absence ajoutée pendant le calcul est acceptable : l'empreinte affichera « modifiées ». Une suppression structurelle, en revanche, casse l'écriture.

**Règle proposée.** Pendant une génération du mois, sont refusées avec `409 GENERATION_EN_COURS` : la création, la suppression et la modification des sessions, des groupes et des choix de rattrapage de ce mois, ainsi que la suppression d'une salle. Les autres modifications de configuration restent permises : l'empreinte les détectera.

### T-16 — Professeur archivé dans un planning existant [Mineur]

Un agent exclut les professeurs archivés du snapshot. Leurs affectations non verrouillées sont alors réaffectées et leurs affectations verrouillées rendent le problème infaisable. Un autre agent les garde. FR-5 parle de « plannings passés » sans les définir.

**Règle proposée.** Un mois est « passé » si son dernier jour est antérieur à la date du jour. Pour un mois non passé, une affectation à un professeur archivé produit `PROFESSEUR_ARCHIVE {teacher_id}` et le snapshot exclut ce professeur. Pour un mois passé, le planning est en lecture seule.

### T-17 — Bandes de charge de FR-23 [Mineur]

FR-23 cite trois situations (« sous-emploi, conforme, sur-emploi dans le seuil ») sans définir « conforme ». Un agent prend `assigned == planned`, un autre une tolérance.

**Règle proposée (à valider par le PM).** En minutes entières : `sous-emploi` si `assigned < planned` ; `conforme` si `assigned == planned` ; `sur-emploi dans le seuil` si `planned < assigned` et que le plafond de T-5 est respecté. Au-delà, il s'agit d'une violation C-6, et non d'une bande.

---

## Recommandation

Avant `bmad-create-epics-and-stories`, ajouter ou resserrer dans la spine, au minimum :
- **AD-11** pour T-1 et T-14 ;
- **AD-6** pour T-2, T-8, T-11, T-12 et T-15 ;
- un nouvel **AD « Verrou »** (T-3) ;
- **AD-5** pour T-4 ;
- un nouvel **AD « Charge »** (T-5) ;
- un nouvel **AD « Rattachement au mois »** (T-6) ;
- **AD-12** pour T-7 ;
- **AD-13** pour T-9 ;
- **AD-9** pour T-10.

T-16 et T-17 peuvent aller dans les Consistency Conventions ou dans le PRD.
