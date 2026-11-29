# Revue des spines — emploi du temps

*Relecteur : grille de contrôle BMAD UX. Fichiers : `DESIGN.md`, `EXPERIENCE.md`, `.memlog.md`. Sources : `prd.md`, `addendum.md`. Date : 2026-11-29.*

## Verdict global

**Adéquat.** Le duo de spines est propre sur le plan mécanique : toutes les références de jetons se résolvent, aucune couleur ne manque de valeur hex, tous les couples texte/fond d'état dépassent 4,5:1, et les trois parcours UJ-1 à UJ-3 sont repris mot pour mot avec un protagoniste, des étapes, un moment clé et un chemin d'échec. Les manques portent sur quelques décisions dont l'architecture et le développement dépendent : la granularité du verrou, le moment où la vérification est relancée, le panneau latéral (modal ou non), la règle d'empilement contredite par les flux, et deux composants structurants sans spécification (la liste de contrôle de préparation, la création d'un mois, de ses sessions et de ses groupes).

Aucun constat critique. 6 élevés, 12 moyens, 12 faibles.

---

## 1. Couverture des parcours — adéquat

Ce qui a été vérifié : UJ-1, UJ-2 et UJ-3 (PRD §2.3) ont chacun une section dans Key Flows. Leurs titres sont repris tels quels, Nadia est nommée, les étapes sont numérotées, chaque flux a un « Moment clé » et un chemin d'échec. Le flux 4 (configuration initiale) est ajouté et marqué `[ASSUMPTION]`, ce qui est correct. J'ai associé FR-1 à FR-27 aux surfaces de l'IA : chaque FR a une surface, sauf FR-12, FR-13 et FR-18, qui sont des règles du moteur et n'en ont pas besoin. Le cas limite de UJ-1 (jeudi 19 férié, allongement) est couvert à l'étape 3.

### Constats

- **high** Rien ne décrit la création d'un mois, de ses sessions et de ses groupes. Pourtant, c'est l'entrée de UJ-1 (étapes 2 et 5) et le cœur de FR-8 et FR-9. Aucune ligne de Component Patterns ne couvre le dialogue « Créer un mois » (choix du mois, cas d'un mois déjà existant), le formulaire de session (type de cours, date de début, date de fin déduite, FR-8), la gestion des groupes (nom, niveau, suppression, FR-9) ou l'option « Dupliquer les groupes de février » (*EXPERIENCE.md › Component Patterns* ; *IA, ligne « Mois : préparation »*). *Correctif :* ajouter les lignes « Dialogue Créer un mois », « Formulaire de session » et « Liste des groupes » (édition dans la ligne, duplication, ce qui se passe quand on supprime un groupe déjà planifié).
- **medium** L'ordre des étapes de préparation se contredit. L'IA donne « sessions et groupes, jours fériés et rattrapages, absences du mois, génération ». UJ-1 traite les jours fériés (étape 3) et les absences (étape 4) avant les sessions et groupes (étape 5). Or le rattrapage dépend des groupes (FR-10, FR-17) : modifier un niveau après avoir choisi un rattrapage peut invalider ce choix (*IA, ligne 32* ; *UJ-1, étapes 3 à 5*). *Correctif :* fixer l'ordre une fois pour toutes (étapes libres ou séquentielles) et aligner UJ-1 dessus.
- **medium** La connexion (FR-27) a une surface, mais ni règle de comportement ni état : identifiants erronés, nombre d'essais, mot de passe oublié avec un compte unique (*IA, ligne « Connexion »* ; *State Patterns*). *Correctif :* ajouter une ligne « Formulaire de connexion » et l'état « Identifiants incorrects ». Pour le mot de passe oublié, renvoyer à l'architecture.
- **medium** À l'étape 7 de UJ-3, Nadia « réexporte le PDF du remplaçant et celui de Sophie ». Le Dialogue Export ne permet de choisir qu'un format et une vue, pas une sélection de professeurs (*UJ-3, étape 7* ; *Component Patterns › Dialogue Export*). *Correctif :* ajouter à la vue « Par professeur » un choix des professeurs concernés, ou corriger le flux pour exporter toute la vue.
- **low** UJ-2 parle de « l'onglet Diagnostic » (étape 2), alors que l'IA dit que le diagnostic « remplace l'onglet Planning » (*IA, règles* ; *UJ-2, étape 2*). *Correctif :* nommer l'onglet affiché, par exemple « Planning » avec un contenu de diagnostic ou un onglet « Diagnostic » qui remplace l'autre, et garder le même nom partout.

## 2. Complétude des jetons — adéquat

Ce qui a été vérifié : les 18 couleurs, 6 styles typographiques, 4 rayons et 5 espacements nommés du frontmatter ont tous une valeur. Les 21 références `{…}` des composants du frontmatter et les 13 références en prose de `DESIGN.md` se résolvent toutes. `EXPERIENCE.md` ne cite que des espaces de noms génériques (`{colors.…}`), sans référence cassée. Les jetons hérités (`background`, `border`, `ring`, `muted`) sont déclarés comme venant de shadcn.

Contrastes calculés (WCAG 2.x) :

| Couple | Ratio | AA texte (4,5) |
|---|---|---|
| primary / primary-foreground | 5,47 | ✔ |
| destructive / blanc | 6,47 | ✔ |
| status-ok / status-ok-surface | 4,79 | ✔ (juste) |
| status-warning / status-warning-surface | 4,84 | ✔ (juste) |
| status-info / status-info-surface | 6,16 | ✔ |
| status-violation / status-violation-surface | 5,91 | ✔ |
| locked / locked-surface | 6,48 | ✔ |
| status-violation (liseré) / row-selected | 6,20 | ✔ (non-texte) |
| row-selected / blanc | **1,04** | ✘ (marque d'état, non-texte, cible 3:1) |
| row-hover / blanc | 1,09 | survol seul, toléré |
| border shadcn (≈ #E5E5E5) / blanc | **1,26** | ✘ (limite d'une cellule cliquable, 3:1) |

### Constats

- **medium** La ligne sélectionnée (`row-selected`, #F0FDFA) se distingue du fond à 1,04:1 seulement : la sélection ne se voit pas, et la couleur la porte seule, ce qui contredit la règle « une couleur ne porte jamais seule une information » (*DESIGN.md, frontmatter `row-selected`* ; *Components › Tableau de planning*). *Correctif :* ajouter un marqueur non coloré (liseré gauche `primary`, case cochée) ou un fond plus soutenu.
- **medium** Une cellule de disponibilité vide n'est délimitée que par la bordure `border` de shadcn, à environ 1,26:1 sur fond blanc. C'est sous le seuil de 3:1 du critère WCAG 1.4.11 pour une cible interactive, et la grille devient illisible (*DESIGN.md › Components › Grille de disponibilités*). *Correctif :* créer un jeton `availability-cell-border` à au moins 3:1, ou des lignes horaires marquées toutes les heures.
- **medium** Plusieurs états visuels nommés n'ont pas de jeton : la variante « Attention » du bandeau (prose seulement), le badge Attention « heures manquantes » (State Patterns), et les 5 statuts de mois (*DESIGN.md, Components, ligne 183* ; *EXPERIENCE.md › IA, tableau des statuts*). *Correctif :* ajouter `compliance-banner-warning`, un `status-badge-*` par statut de mois (ou une table de correspondance statut → jeton), et réutiliser `load-badge-under` ou un badge `warning` explicite pour les heures manquantes.
- **medium** La cellule active du tableau n'a pas d'aspect défini, alors que la navigation par flèches et `Entrée` en dépend (*EXPERIENCE.md › Interaction Primitives › Tableau* ; *DESIGN.md › Tableau de planning*). *Correctif :* définir l'anneau ou le contour de la cellule active (`ring`, 2 px, distinct de `row-selected`).
- **low** `diagnostic-card.border` (frontmatter) ne précise pas qu'il s'agit d'une bordure gauche, contrairement à la prose. La cause « en `{typography.body}` gras » n'a pas de graisse en jeton (*DESIGN.md, lignes 103 à 106 et 191*). *Correctif :* `border-left` et une graisse explicite (600).
- **low** `fontFamily` vaut `'Aptos Display'` ou `'Aptos'` sans pile de repli dans le YAML. Un consommateur qui n'extrait que le frontmatter perd le repli Segoe UI (*DESIGN.md, lignes 29 à 61*). *Correctif :* mettre la pile complète dans `fontFamily`.
- **low** `status-violation` et `destructive` ont la même valeur (#B91C1C). Leur distinction ne tient qu'à l'usage, alors que la prose les oppose (*DESIGN.md, Colors*). *Correctif :* l'assumer explicitement ou nuancer `destructive`.

## 3. Couverture des composants — mince

Ce qui a été vérifié : la liste croisée des composants de `DESIGN.md › Components` (9 composants propres) et de `EXPERIENCE.md › Component Patterns` (16 lignes), ainsi que les noms utilisés dans l'IA, State Patterns et Key Flows. Les composants shadcn sans modification sont listés, ce qui est correct. En commun : Tableau de planning, Indicateur de verrou, Bandeau de conformité, Carte de diagnostic, Grille de disponibilités, et le Bouton principal, qui correspond au Bouton Générer.

### Constats

- **high** La « liste de contrôle » est le squelette de deux surfaces : la préparation en 4 étapes et le premier lancement. Elle est citée dans l'IA, State Patterns, UJ-1 et le flux 4, mais n'a de ligne ni dans `DESIGN.md` ni dans `EXPERIENCE.md`. Rien ne dit quels états prend une étape (à faire, terminée, bloquante, avertissement), ni quels critères la terminent ou quel aspect elle prend (*EXPERIENCE.md, lignes 32 et 102* ; *flux 4*). *Correctif :* ajouter une ligne « Liste de contrôle » dans les deux spines : états, règle de blocage (seule l'étape groupes bloque ? heures manquantes non bloquantes), lien vers l'écran.
- **high** Le panneau latéral est contradictoire. Les panneaux de charge et de remplacement sont des `Sheet` shadcn, donc modaux par défaut (voile, focus piégé). Mais `DESIGN.md › Layout` et `Responsive` décrivent un panneau à côté du tableau, qui reste utilisable : un clic sur un professeur filtre le tableau. En plus, Component Patterns dit « ouvert par défaut après une génération », alors que Responsive dit « fermé par défaut après le premier affichage » entre 1280 et 1439 px (*EXPERIENCE.md, lignes 87, 92 et 141 à 142* ; *DESIGN.md, ligne 160*). *Correctif :* décider entre un panneau non modal (composant propre, pas un `Sheet`) et un `Sheet` non modal, puis fixer une seule règle d'ouverture par défaut selon la largeur.
- **medium** Le badge de niveau a un aspect (étoile pour un niveau préféré) mais pas de comportement : comment cocher les niveaux autorisés et préférés dans la fiche professeur, et que se passe-t-il quand on retire un niveau autorisé qui était préféré (FR-5, préférés ⊂ autorisés) ? (*DESIGN.md, ligne 190* ; *EXPERIENCE.md, aucune ligne*). *Correctif :* ajouter une ligne « Sélecteur de niveaux » dans Component Patterns.
- **medium** Plusieurs composants de `EXPERIENCE.md` n'ont aucun aspect dans `DESIGN.md` : les options grisées avec leur raison (Cellule Professeur et Salle), le panneau Remplacement (charge avant/après), l'Étape de rattrapage, la carte « Calcul en cours », le Dialogue Export, le statut de mois (*DESIGN.md › Components*). *Correctif :* au minimum une ligne chacun pour l'option désactivée avec raison, la carte de calcul et le statut de mois. Les autres peuvent renvoyer explicitement à shadcn.
- **low** La marque d'établissement n'a pas de comportement : formats et poids du logo, affichage sans logo, présence sur les exports (*DESIGN.md, ligne 193* ; *IA, ligne « Établissement »*). *Correctif :* une ligne dans Component Patterns.

## 4. Couverture des états — adéquat

Ce qui a été vérifié : pour chaque surface de l'IA, les états attendus (vide, chargement, erreur, conflit, données périmées) ont été confrontés à State Patterns. Sont bien couverts : le premier lancement, les listes vides, le chargement, le calcul, la génération réussie, l'infaisabilité, les violations, les données modifiées, la source des jours fériés injoignable, les heures manquantes, le refus de modification, l'erreur réseau, la session expirée, le professeur archivé et l'absence de candidat.

### Constats

- **high** Le moment où la vérification FR-14 est relancée n'est pas tranché. Le bandeau « reflète toujours la dernière vérification », et « l'export reste possible seulement si la vérification relancée sur les données actuelles donne 0 violation ». Mais rien ne dit si elle se relance automatiquement après chaque changement (affectation, absence, seuil, jour férié, type de cours) ou par une action, et le bandeau propose « Relancer la génération », pas « Revérifier ». Le blocage de l'export (FR-26) en dépend directement (*EXPERIENCE.md, lignes 85, 109 et 93*). *Correctif :* l'écrire explicitement, par exemple « vérification automatique après toute modification de donnée qui touche le mois ; le statut "À revoir" bloque l'export tant que la vérification n'est pas à 0 ».
- **high** La règle « un `Sheet` ou un `Dialog` ne s'ouvre jamais par-dessus un autre » est contredite par plusieurs flux. Une absence saisie dans la fiche professeur, ouverte en `Sheet` depuis la préparation, ouvre le panneau Remplacement, lui aussi un `Sheet`. « Valider les remplacements » demande une confirmation, donc un dialogue sur le `Sheet`. Une suppression dans un `Sheet` ouvre un `AlertDialog`. Dans UJ-2, une piste ouvre un `Sheet` (liste des professeurs) qui mène à la fiche de Claire (*EXPERIENCE.md, lignes 46, 91, 92 et 122* ; *UJ-2, étape 4*). *Correctif :* décrire le remplacement du contenu dans le même `Sheet` (avec retour), et autoriser explicitement un `AlertDialog` de confirmation au-dessus d'un `Sheet`, ou supprimer ces confirmations.
- **medium** Le statut « Calcul en cours » apparaît dans la liste des mois (State Patterns), mais pas dans le tableau des statuts d'un mois (*EXPERIENCE.md, lignes 49 à 57 et 105*). *Correctif :* l'ajouter au tableau des statuts.
- **medium** Il manque des états d'échec technique : un calcul en erreur côté serveur, ou qui dépasse nettement 2 minutes sans limite dure (UJ-1 dit seulement que la carte « continue »), et un export en cours ou en échec (*State Patterns* ; *UJ-1, chemin d'échec*). *Correctif :* ajouter « Échec du calcul » (message, retour à la préparation, planning précédent conservé) et « Export en cours / échoué ».
- **low** Petits états absents : des filtres sans résultat (dont « violations seulement » à 0), une liste des mois vide une fois la configuration terminée, un mois créé alors qu'il existe déjà, et le statut d'un mois « Exporté » dont le planning a changé après un remplacement (*State Patterns*). *Correctif :* une ligne chacun, ou une règle générique.

## 5. Couverture des références visuelles — solide

Ce qui a été vérifié : le dossier de travail contient seulement `imports/` (vide) et `.working/` (vide). `mockups/` et `wireframes/` n'existent pas, ce qui est cohérent avec la voie rapide. Aucune spine ne cite de fichier absent. La règle « les spines priment » est énoncée une seule fois (*EXPERIENCE.md › Mockups*).

### Constats

- **low** Les dossiers `mockups/` et `wireframes/` sont absents, et pas seulement vides. C'est sans incidence, mais un outil qui s'attend à les trouver pourrait échouer (*racine du dossier de travail*). *Correctif :* rien, ou les créer vides.

## 6. Surcharge et surspécification — solide

Les spines restent sobres, et presque tout ce qu'elles contiennent sert aux consommateurs : messages exemples, règles de portée, tri des candidats.

### Constats

- **low** La section *Internationalisation* répète en partie *Foundation › Langue et formats* : textes externalisés, formats selon la locale (*EXPERIENCE.md, lignes 22 et 147 à 152*). *Correctif :* garder le détail dans *Internationalisation* et un renvoi dans *Foundation*.
- **low** Détourner `Ctrl+F` de la recherche du navigateur est une surspécification risquée, encore à l'état d'hypothèse (*Interaction Primitives, ligne 120*). *Correctif :* utiliser un raccourci propre (`/` ou `Ctrl+K`), ou laisser le choix à l'implémentation.
- **low** Le modèle de nom de fichier ne prévoit que `.xlsx`, alors que plusieurs vues et le PDF sont possibles (*Dialogue Export*). *Correctif :* une extension variable, et une règle pour l'export de plusieurs vues : un fichier à onglets, ou une archive.

## 7. Discipline d'héritage — adéquat

Ce qui a été vérifié : les chemins `sources` se résolvent vers `prds/prd-emploi-du-temps-2026-11-29/`. Les titres UJ-1 à UJ-3 sont repris mot pour mot. Les termes du glossaire (Responsable planning, mois de planification, session, séance, affectation verrouillée, rattrapage, sur-emploi, sous-emploi) sont employés tels quels. Les noms de composants sont stables d'une section à l'autre. Les dérogations du journal (`.memlog.md`) sur la police et la grille du lundi au samedi sont bien reportées dans les deux spines.

### Constats

- **high** La granularité du verrou n'est pas tranchée, et elle s'écarte du glossaire. Pour le PRD, l'*affectation* est le couple professeur + salle d'une séance, et c'est elle qui est verrouillée. Les spines posent un cadenas « dans la cellule professeur ou salle verrouillée », ajoutent en plus une colonne « verrou », et la salle se change toujours pour tout le groupe. Un consommateur ne sait pas si le verrou porte sur le champ ou sur l'affectation, ni si changer le professeur verrouille aussi la salle. Cela touche le modèle de données et le solveur (*DESIGN.md, ligne 185* ; *EXPERIENCE.md, lignes 81 à 84* ; *PRD §3 et FR-21*). *Correctif :* trancher entre un verrou par champ (professeur et salle séparément) et un verrou d'affectation. Puis aligner la colonne, le cadenas, le compteur et les options de déverrouillage.
- **medium** Le journal indique que Julien a validé les hypothèses 1, 3, 5, 6 et 7 (shadcn, rattrapage sans valeur par défaut, calcul en arrière-plan, flux 4, exports). Pourtant, les spines les marquent encore `[ASSUMPTION]`. La numérotation 1 à 7 n'est écrite nulle part, donc on ne sait pas lesquelles restent ouvertes (*.memlog.md, ligne 23* ; *EXPERIENCE.md, lignes 19, 89, 105 et 202*). *Correctif :* retirer ces marqueurs ou les passer en « validé », et lister les hypothèses encore ouvertes (palette, thème clair, ton impersonnel, `Ctrl+F`, duplication des groupes, portée FR-21).
- **low** Écarts de traçabilité mineurs. FR-27 (connexion) est cité pour « un seul établissement par installation », qui relève du glossaire et de §8.2. « Intensif matin », un type de cours dans le PRD, sert aussi de nom de session. Le logo de l'établissement n'existe pas dans le PRD (*EXPERIENCE.md, lignes 21 et 169* ; *flux 4*). *Correctif :* corriger la référence, distinguer le nom de session du type de cours, signaler le logo comme ajout UX.

## 8. Adéquation de forme — solide

`DESIGN.md` suit l'ordre canonique (Brand & Style → Colors → Typography → Layout & Spacing → Elevation & Depth → Shapes → Components → Do's and Don'ts), et son frontmatter respecte la spécification. `EXPERIENCE.md` contient toutes les sections attendues (Foundation, Information Architecture, Voice and Tone, Component Patterns, State Patterns, Interaction Primitives, Accessibility Floor, Key Flows), ainsi que Responsive & Platform et Inspiration & Anti-patterns, conformes aux exemples. Deux sections sont ajoutées. *Internationalisation* se justifie par la décision de diffuser le produit à d'autres Alliances. *Mockups* est courte et porte la règle de priorité.

### Constats

- **low** Le frontmatter de `DESIGN.md` porte des clés hors spécification (`status`, `created`, `updated`). C'est sans incidence pour un résolveur tolérant (*DESIGN.md, lignes 4 à 6*). *Correctif :* rien, ou les déplacer en commentaire.

---

## Notes mécaniques

- **Références de jetons** : 34 sur 34 se résolvent. Aucune valeur hex manquante. Aucune référence de `EXPERIENCE.md` ne pointe vers un jeton inexistant.
- **Noms incohérents** : « onglet Diagnostic » (UJ-2) contre « remplace l'onglet Planning » (IA). « Bouton principal » (DESIGN) correspond à « Bouton Générer » (EXPERIENCE), ce qui est acceptable, mais à rapprocher. « Calcul en cours » est utilisé comme statut sans figurer dans le tableau des statuts.
- **Règles contradictoires** : l'ouverture par défaut du panneau de charge (Component Patterns contre Responsive) ; l'interdiction d'empiler contre les flux qui ouvrent un `Sheet` ou un dialogue depuis un `Sheet`.
- **Frontmatter** : les `sources` de `EXPERIENCE.md` se résolvent. La pile de repli de `fontFamily` est absente du YAML. Clés hors spécification dans `DESIGN.md`, sans incidence.
- **Journal** : les dérogations (police, grille du lundi au samedi) sont reportées. Les hypothèses validées ne sont pas reportées (marqueurs `[ASSUMPTION]` restants), et la numérotation 1 à 7 ne correspond à rien d'écrit.
- **Couverture FR** : FR-1 à FR-27 ont tous une surface, sauf FR-12, FR-13 et FR-18 (règles du moteur, pas de surface nécessaire). Aucune surface ne montre la satisfaction des préférences P-1 à P-4, ce qui est acceptable en V1.
