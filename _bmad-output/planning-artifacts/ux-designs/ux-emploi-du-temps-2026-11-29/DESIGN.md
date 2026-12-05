---
name: emploi du temps
description: Application web de planification mensuelle des cours (professeur et salle par séance) pour les Alliances françaises. Marque propre et neutre, personnalisable par établissement. shadcn/ui ; ce DESIGN.md précise seulement les écarts par rapport aux valeurs par défaut.
status: final
created: 2026-11-29
updated: 2026-12-05
colors:
  # Écarts par rapport à shadcn. Les jetons non listés (background, foreground,
  # muted, muted-foreground, card, popover, border, input, ring) héritent de shadcn
  # (palette « neutral »). [ASSUMPTION] Valeurs proposées en voie rapide, à valider.
  primary: '#0F766E'
  primary-foreground: '#FFFFFF'
  destructive: '#DC2626'
  destructive-foreground: '#FFFFFF'
  # Couleurs d'état : toujours accompagnées d'une icône et d'un libellé.
  status-ok: '#15803D'
  status-ok-surface: '#F0FDF4'
  status-warning: '#B45309'
  status-warning-surface: '#FFFBEB'
  status-info: '#1D4ED8'
  status-info-surface: '#EFF6FF'
  status-violation: '#B91C1C'
  status-violation-surface: '#FEF2F2'
  locked: '#6D28D9'
  locked-surface: '#F5F3FF'
  row-hover: '#F5F5F5'
  row-selected: '#F0FDFA'
  row-selected-marker: '#0F766E'
  active-cell-ring: '#0F766E'
  unavailability-cell: '#525252'
  unavailability-cell-border: '#737373'
typography:
  # Famille Aptos (choix de Julien) : Aptos Display pour les titres, Aptos pour le texte.
  # Pile de repli complète dans chaque fontFamily. Chiffres tabulaires.
  page-title:
    fontFamily: "'Aptos Display', 'Aptos', 'Segoe UI', system-ui, sans-serif"
    fontSize: 22px
    fontWeight: '600'
    lineHeight: '1.3'
  section-title:
    fontFamily: "'Aptos Display', 'Aptos', 'Segoe UI', system-ui, sans-serif"
    fontSize: 16px
    fontWeight: '600'
    lineHeight: '1.4'
  body:
    fontFamily: "'Aptos', 'Segoe UI', system-ui, sans-serif"
    fontSize: 14px
    fontWeight: '400'
    lineHeight: '1.5'
  table:
    fontFamily: "'Aptos', 'Segoe UI', system-ui, sans-serif"
    fontSize: 13px
    fontWeight: '400'
    lineHeight: '1.4'
  numeric:
    fontFamily: "'Aptos', 'Segoe UI', system-ui, sans-serif"
    fontSize: 13px
    fontWeight: '500'
    lineHeight: '1.4'
    letterSpacing: 0em
  label:
    fontFamily: "'Aptos', 'Segoe UI', system-ui, sans-serif"
    fontSize: 12px
    fontWeight: '500'
    lineHeight: '1.3'
rounded:
  sm: 4px
  md: 6px
  lg: 8px
  full: 9999px
spacing:
  # Échelle Tailwind héritée (base 4 px). Jetons nommés propres au produit :
  table-row: 36px
  table-row-compact: 28px
  sidebar: 232px
  side-panel: 400px
  page-gutter: 24px
components:
  button-primary:
    background: '{colors.primary}'
    foreground: '{colors.primary-foreground}'
    radius: '{rounded.md}'
  compliance-banner-ok:
    background: '{colors.status-ok-surface}'
    foreground: '{colors.status-ok}'
    radius: '{rounded.md}'
  compliance-banner-violation:
    background: '{colors.status-violation-surface}'
    foreground: '{colors.status-violation}'
    radius: '{rounded.md}'
  compliance-banner-warning:
    background: '{colors.status-warning-surface}'
    foreground: '{colors.status-warning}'
    radius: '{rounded.md}'
  month-status-preparing:
    background: '{colors.muted}'
    foreground: '{colors.muted-foreground}'
    radius: '{rounded.full}'
  month-status-computing:
    background: '{colors.status-info-surface}'
    foreground: '{colors.status-info}'
    radius: '{rounded.full}'
  month-status-ok:
    background: '{colors.status-ok-surface}'
    foreground: '{colors.status-ok}'
    radius: '{rounded.full}'
  month-status-review:
    background: '{colors.status-warning-surface}'
    foreground: '{colors.status-warning}'
    radius: '{rounded.full}'
  month-status-infeasible:
    background: '{colors.status-violation-surface}'
    foreground: '{colors.status-violation}'
    radius: '{rounded.full}'
  tab-status-done:
    icon: '{colors.status-ok}'
  tab-status-todo:
    icon: '{colors.muted-foreground}'
  tab-status-warning:
    icon: '{colors.status-warning}'
  tab-status-blocking:
    icon: '{colors.status-violation}'
  option-disabled:
    foreground: '{colors.muted-foreground}'
    reason-typography: '{typography.label}'
  computing-card:
    background: '{colors.card}'
    border: '{colors.border}'
    radius: '{rounded.lg}'
  value-modified-for-month:
    background: '{colors.status-info-surface}'
    foreground: '{colors.status-info}'
    radius: '{rounded.sm}'
  level-pill-off:
    border: '1px dashed {colors.muted-foreground}'
    foreground: '{colors.muted-foreground}'
    radius: '{rounded.full}'
  level-pill-allowed:
    border: '1px solid {colors.primary}'
    foreground: '{colors.primary}'
    radius: '{rounded.full}'
  level-pill-preferred:
    background: '{colors.primary}'
    foreground: '{colors.primary-foreground}'
    radius: '{rounded.full}'
  side-panel:
    width: '{spacing.side-panel}'
    background: '{colors.background}'
    border-left: '{colors.border}'
  load-badge-under:
    background: '{colors.status-warning-surface}'
    foreground: '{colors.status-warning}'
    radius: '{rounded.full}'
  load-badge-ok:
    background: '{colors.status-ok-surface}'
    foreground: '{colors.status-ok}'
    radius: '{rounded.full}'
  load-badge-over:
    background: '{colors.status-info-surface}'
    foreground: '{colors.status-info}'
    radius: '{rounded.full}'
  lock-indicator:
    foreground: '{colors.locked}'
    background: '{colors.locked-surface}'
    radius: '{rounded.sm}'
  diagnostic-card:
    background: '{colors.status-violation-surface}'
    border-left: '4px solid {colors.status-violation}'
    radius: '{rounded.lg}'
    title-weight: '600'
  schedule-table-row:
    height: '{spacing.table-row}'
    hover: '{colors.row-hover}'
    selected: '{colors.row-selected}'
    selected-marker: '3px left {colors.row-selected-marker}'
    active-cell: '2px inset {colors.active-cell-ring}'
    typography: '{typography.table}'
  unavailability-cell-on:
    background: '{colors.unavailability-cell}'
    foreground: '#FFFFFF'
    radius: '{rounded.sm}'
  unavailability-cell-off:
    background: '{colors.background}'
    border: '{colors.unavailability-cell-border}'
    radius: '{rounded.sm}'
  establishment-brand:
    typography: '{typography.section-title}'
---

## Brand & Style

**emploi du temps** est un outil de travail : il remplace cinq heures de puzzle sous Excel par un calcul fiable. Son style découle de cette promesse : sobre, dense et rassurant. L'interface ressemble à un bon tableur bien rangé, pas à une application grand public. Le plaisir vient de la certitude (« 0 violation »), pas de la décoration.

La marque est **propre et neutre** : le produit doit pouvoir être diffusé à d'autres Alliances françaises. L'interface ne reprend aucun élément de la charte Alliance française. Chaque établissement apparaît par son **nom** et son **logo** facultatif dans l'en-tête et sur les exports (`establishment-brand`). Le reste de l'identité appartient au produit.

L'interface hérite de **shadcn/ui** (validé par Julien ; versions à fixer en architecture). Ce document ne décrit que les écarts : la couleur principale, le vocabulaire des états et quelques composants propres au produit.

## Colors

Règle : **une couleur ne porte jamais seule une information.** Chaque état associe une couleur, une icône et un libellé. Ratio de contraste visé : au moins 4,5:1 pour chaque couple texte/fond ci-dessous (WCAG AA). Thème clair seulement en V1 [ASSUMPTION].

- **Primaire, sarcelle (`#0F766E`)** : boutons principaux, élément de navigation actif. Elle a été choisie pour ne rappeler ni le bleu ni le rouge de l'Alliance française. [ASSUMPTION]
- **Conforme (`status-ok`, `#15803D`)** : le bandeau « 0 violation » et le badge de charge « Conforme ».
- **Attention (`status-warning`, `#B45309`)** : le sous-emploi, les heures manquantes après un rattrapage, et les données modifiées depuis la génération.
- **Information (`status-info`, `#1D4ED8`)** : le sur-emploi resté dans le seuil. Ce n'est pas une faute, c'est un signal.
- **Violation (`status-violation`, `#B91C1C`)** : les violations, les diagnostics d'infaisabilité et le blocage de l'export. Elle n'est jamais utilisée pour une action destructive banale : la suppression utilise `destructive` (`#DC2626`), un rouge plus vif réservé aux boutons de suppression.
- **Verrou (`locked`, `#6D28D9`)** : les affectations verrouillées, et uniquement elles.
- **Surfaces d'état (`*-surface`)** : les fonds pâles des bandeaux et des badges, avec un texte de la couleur d'état correspondante.
- **Sélection et focus** : `row-selected-marker` et `active-cell-ring` (sarcelle) marquent la ligne sélectionnée et la cellule active. Le fond `row-selected` seul ne suffit pas (contraste de 1,04:1 sur blanc).
- **Bordure des cellules de la grille** (`unavailability-cell-border`, `#737373`) : 4,7:1 sur blanc, au-dessus du seuil de 3:1 pour une cible interactive (WCAG 1.4.11).
- **Cellule indisponible** (`unavailability-cell`, `#525252`, gris neutre foncé) : 7,8:1 sur blanc. Un gris plutôt que la sarcelle : une case cochée signale une contrainte, pas une action.


## Typography

La typographie repose sur la famille **Aptos**, choisie par Julien. **Aptos Display** sert aux titres (`page-title`, `section-title`), où sa coupe d'affichage convient. **Aptos**, la version texte de la même famille, sert au corps, aux tableaux et aux libellés, parce qu'elle reste plus lisible en petite taille. Les chiffres tabulaires (`font-variant-numeric: tabular-nums`) sont activés dans les tableaux, la charge et les horaires, pour que les heures s'alignent en colonne.

[NOTE FOR UX] Aptos est une police Microsoft, installée avec Windows 11 et Office récents, mais absente de Google Fonts. Sa licence pour un usage en police web reste à vérifier en architecture ; à défaut, le repli Segoe UI ou système s'applique. Le support des chiffres tabulaires est aussi à vérifier.

- `page-title` (22 px, 600) : le titre de page, par exemple « Planning de mars 2027 ».
- `section-title` (16 px, 600) : les titres de section, de panneau et de carte, ainsi que le nom de l'établissement.
- `body` (14 px) : les formulaires, les messages et les diagnostics.
- `table` (13 px) et `numeric` (13 px, 500) : les cellules du tableau de planning et les volumes horaires.
- `label` (12 px, 500) : les badges, les en-têtes de colonne et les aides de champ.


## Layout & Spacing

L'échelle d'espacement Tailwind est héritée (base de 4 px). La mise en page est pensée pour un **ordinateur** (au moins 1280 px de large) :

- une **barre latérale** fixe (`spacing.sidebar`, 232 px) ;
- une **zone de contenu** pleine largeur : le tableau de planning a besoin de toute la place disponible, sans largeur maximale ;
- un **panneau latéral non modal** (`spacing.side-panel`, 400 px), ouvert à droite pour la charge des professeurs ou les remplaçants. Le tableau reste visible à côté ;
- une marge de page de `spacing.page-gutter` (24 px).

Les lignes du tableau mesurent 36 px (`table-row`). Une densité compacte de 28 px (`table-row-compact`) est proposée par un réglage d'affichage.

## Elevation & Depth

Hérité de shadcn. Seuls les éléments flottants (menus, listes déroulantes, dialogues, panneau latéral) portent une ombre. Le tableau, les cartes et les bandeaux restent à plat, séparés par des bordures fines. La hiérarchie passe par l'espacement et la typographie, pas par les ombres.

## Shapes

Des angles discrets, pour un rendu d'outil : `rounded.sm` (4 px) pour les champs, les cellules de la grille d'indisponibilités et le verrou ; `rounded.md` (6 px) pour les boutons et les bandeaux ; `rounded.lg` (8 px) pour les cartes, les dialogues et les cartes de diagnostic. La forme de pilule (`rounded.full`) est réservée aux badges d'état et de niveau CECRL.

## Components

Ces composants shadcn sont utilisés sans modification : `Button` (hors variante principale), `Input`, `Select`, `Combobox`, `Checkbox`, `Dialog`, `AlertDialog`, `Sheet`, `Tabs`, `Tooltip`, `Toast`, `Badge`, `Table`, `DropdownMenu`, `Progress`, `Calendar`, `Popover`, `Skeleton`.

Les composants propres au produit, ou ajustés :

- **Bouton principal** (`button-primary`) : fond `{colors.primary}`, angle `{rounded.md}`. Il y en a un seul par écran, par exemple « Générer le planning » ou « Exporter ».
- **Bandeau de conformité** : il est fixé en haut du planning.
  - `compliance-banner-ok` : une icône de validation et « 0 violation · vérifié à … ».
  - `compliance-banner-violation` : une icône d'alerte, le nombre de violations et le lien « Voir les violations ».
  - `compliance-banner-warning` : une icône d'information et « Des données ont changé depuis la génération », quand la vérification reste à 0 violation.
- **Tableau de planning** (`schedule-table-row`) : un `Table` shadcn avec un en-tête collant, des lignes de `{spacing.table-row}`, un survol `{colors.row-hover}` et une sélection `{colors.row-selected}` doublée d'un liseré gauche `{colors.row-selected-marker}` de 3 px. La cellule active (navigation au clavier) porte un contour intérieur de 2 px `{colors.active-cell-ring}`. Les colonnes d'heures et de volume utilisent `{typography.numeric}`. Une ligne en violation porte un liseré gauche `{colors.status-violation}` et une icône.
- **Indicateur de verrou** (`lock-indicator`) : une icône de cadenas `{colors.locked}` sur un fond `{colors.locked-surface}`, dans la cellule professeur ou salle verrouillée.
- **Badge de charge** : une pilule avec une icône et un libellé.
  - `load-badge-under` : flèche vers le bas, « Sous-emploi ».
  - `load-badge-ok` : coche, « Conforme ».
  - `load-badge-over` : flèche vers le haut, « Sur-emploi ».
- **Sélecteur de niveaux** (`level-pill-*`) : six pastilles A1 à C2, avec trois aspects. Non autorisé : contour en pointillés gris (`level-pill-off`). Autorisé : contour sarcelle (`level-pill-allowed`). Préféré : fond sarcelle et étoile (`level-pill-preferred`). La différence ne repose pas que sur la couleur : pointillés, contour plein, puis fond plein avec étoile.
- **Marque « modifié pour ce mois »** (`value-modified-for-month`) : une petite étiquette d'information à côté d'une valeur du mois qui diffère de l'habituelle, suivie du lien « Habituel : 32 h · Reprendre ».
- **Tableaux de configuration** : même anatomie que le tableau de planning. La cellule en édition porte le contour `{colors.active-cell-ring}`. Une ligne qui vient d'être ajoutée porte brièvement le liseré `{colors.row-selected-marker}` et la mention « ✓ Enregistré ».
- **Badge de niveau** : une pilule neutre (`Badge` variante `outline`) avec le niveau CECRL (A1 à C2). Les niveaux préférés portent une étoile pleine, les niveaux seulement autorisés n'en ont pas.
- **Carte de diagnostic** (`diagnostic-card`) : un fond `{colors.status-violation-surface}`, une bordure gauche `{colors.status-violation}` et un angle `{rounded.lg}`. Elle contient une cause en `{typography.body}` gras, puis les pistes de solution sous forme de boutons secondaires.
- **Grille des indisponibilités récurrentes** : six colonnes, du lundi au samedi, et des lignes de 30 minutes. Un professeur est disponible par défaut : une cellule cochée est **indisponible** et prend `unavailability-cell-on` (`{colors.unavailability-cell}`) ; une cellule vide est disponible et prend `unavailability-cell-off` (fond `background`, bordure `{colors.unavailability-cell-border}`). Les hachures restent réservées aux horaires des types de cours, affichés comme repères. Les heures pleines portent un trait plus marqué que les demi-heures.
- **Statut de mois** (`month-status-*`) : une pilule avec une icône et un libellé. « En préparation » (`preparing`, neutre), « Calcul en cours » (`computing`, information), « Généré · conforme » (`ok`, conforme), « À revoir » (`review`, attention), « Infaisable » (`infeasible`, violation). « Exporté » s'ajoute comme mention texte avec la date, sans pilule.
- **Barre d'onglets avec état** (`tab-status-*`) : le `Tabs` shadcn, avec une icône d'état devant chaque libellé (coche, cercle vide, triangle d'attention, croix) dans la couleur du jeton correspondant. L'onglet actif garde le soulignement `{colors.primary}` de 2 px. Le résumé de l'onglet (« 2 sessions · 9 groupes ») s'affiche en `{typography.label}` sous le libellé, en `{colors.muted-foreground}`.
- **Option désactivée avec raison** (`option-disabled`) : dans une `Combobox`, le nom est en `{colors.muted-foreground}` et la raison est écrite dessous en `{typography.label}`. Il n'y a pas d'icône d'interdiction.
- **Carte de calcul** (`computing-card`) : une carte centrée à la place du tableau, avec une `Progress` indéterminée, le temps écoulé en `{typography.numeric}` et un bouton secondaire « Annuler ».
- **Panneau latéral** (`side-panel`) : un panneau **non modal**, sans voile, à droite du contenu, avec une bordure gauche `{colors.border}`. Il affiche la charge des professeurs ou le remplacement. Contrairement au `Sheet` shadcn, il n'a ni voile ni piège de focus (règles d'usage : `EXPERIENCE.md › Information Architecture`).
- **Marque d'établissement** (`establishment-brand`) : le logo, d'une hauteur maximale de 32 px, et le nom en `{typography.section-title}`, en haut de la barre latérale.

## Do's and Don'ts

| À faire | À éviter |
|---|---|
| Associer une icône et un libellé à chaque couleur d'état | Signaler un état par la couleur seule |
| Réserver `status-violation` aux contraintes strictes et à l'infaisabilité | L'utiliser pour une simple suppression ou un champ requis |
| Réserver `locked` aux affectations verrouillées | Utiliser le violet pour la décoration |
| Utiliser des chiffres tabulaires pour toutes les heures et tous les volumes | Laisser des chiffres proportionnels dans les colonnes d'heures |
| Donner toute la largeur au tableau de planning | Enfermer le planning dans une colonne étroite centrée |
| Afficher le nom et le logo de l'établissement, sans autre marque | Reprendre la charte, le logo ou les couleurs de l'Alliance française |
| Garder un seul bouton principal par écran | Mettre plusieurs boutons sarcelle concurrents |
