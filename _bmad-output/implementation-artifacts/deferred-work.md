- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-initialiser-le-depot-le-squelette-et-la-ci.md`
  summary: Vérifier en CI que chaque clé `app.*` utilisée par la SPA existe dans `i18n/fr.json`, et tester `t()` (recherche imbriquée, clé absente, paramètres).
  evidence: La SPA n'a aucun lanceur de tests ; une clé renommée dans `fr.json` s'afficherait brute avec une CI verte. À traiter avec la story 1.3 (premiers textes de la coquille), par exemple avec Vitest.
- source_spec: `_bmad-output/implementation-artifacts/spec-1-1-initialiser-le-depot-le-squelette-et-la-ci.md`
  summary: Rendre les contrats import-linter `ortools` et `sqlalchemy` robustes aux nouveaux paquets (aujourd'hui, les modules sources sont listés à la main).
  evidence: Un nouveau paquet `edt.adapters.x` ou `edt.x` ne serait soumis à aucune interdiction ; à revoir à l'arrivée de SQLAlchemy (1.2) ou d'OR-Tools (4.2).
