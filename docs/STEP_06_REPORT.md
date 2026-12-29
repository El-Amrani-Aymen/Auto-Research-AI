# Étape 6 — Agent Extraction et jeu de référence

## Fait

- Extension de `ExtractionCard` avec les dix champs cardiologiques B13.4. Chaque champ renseigné exige une preuve dans le contrat Pydantic.
- Ajout de l'agent d'extraction, qui prend des chunks de résumé ou de texte intégral et vérifie que chaque citation est une sous-chaîne exacte du chunk indiqué.
- Ajout du découpage de texte de résumé et d'un parseur de sections PMC JATS en chunks adressables.
- Ajout du prompt versionné `extraction-v1`, qui considère le texte source comme une donnée non fiable et demande d'ignorer toute instruction qu'il contient.
- Ajout du calcul précision/rappel/F1 par champ et en micro-moyenne, ainsi que du guide de format du jeu de référence sous `evaluation/reference/README.md`.
- Aucun nouveau package ajouté.

## Critères d'acceptation

- **OK (code)** — toute valeur extraite non nulle exige une entrée de preuve associée dans `ExtractionCard`; test de contrat dans `tests/test_extraction.py`.
- **OK (code)** — les citations sont contrôlées par sous-chaîne exacte dans le chunk cité; tests de citation acceptée et rejetée.
- **OK** — prompt versionné avec protection contre les instructions présentes dans les documents; test hors réseau sur texte contenant une instruction hostile.
- **OK (code)** — prise en charge des résumés et parsing PMC JATS en chunks; tests hors réseau.
- **F1 non mesuré (dispense B15)** — aucun jeu humain n'est fourni pour ce PFA; la décision de périmètre est documentée ci-dessous. Aucun résultat synthétique n'est présenté comme performance du modèle.
- **Sans objet pour le PFA démonstratif** — aucun seuil F1 n'est déclaré puisque le benchmark humain est dispensé. Un seuil sera nécessaire pour une évaluation scientifique ultérieure.

## Tests

- `pytest` (répertoire temporaire Windows externe au dépôt) : **41 passed / 41**.
- `ruff check .` : **OK**.
- `mypy .` : **OK**, aucun problème dans 41 fichiers source.
- Couverture : non mesurée.
- `git diff --check` : OK.

## Décisions prises

- Voir D-020 dans `docs/DECISIONS.md` : champs cardiologiques ajoutés à `ExtractionCard`; les preuves sont validées par citation exacte; les scores exigent un jeu annoté vérifié.
- Les valeurs sont comparées après normalisation Unicode, casse et espaces; les champs liste sont comparés comme ensembles d'éléments exacts. Les résultats de cette métrique doivent être interprétés avec l'encadrant.

## Évaluation scientifique ultérieure (hors périmètre PFA retenu)

- Pour mesurer le F1 réel plus tard, fournir un jeu humain au format JSONL décrit dans `evaluation/reference/README.md`.
- Le seuil de F1 devra alors être convenu avec l'encadrant.
- Ces deux points ne bloquent pas la démonstration PFA selon B15.

## Risques constatés

- Sans données de référence, ni la performance d'extraction ni la barrière G3 ne peuvent être déclarées satisfaisantes. Aucune annotation ni score n'a été inventé.
- Le parsing PMC couvre les sections JATS `<sec>` et leurs paragraphes; tableaux, figures, suppléments et mises en page PMC atypiques ne sont pas encore traités.
- L'appel LLM réel n'a pas été évalué; les tests utilisent `MockLLM` et des fixtures.

## Prochaine étape proposée

La poursuite vers l'étape 7 est autorisée par la décision de périmètre B15. L'étape 7 est désormais réalisée; voir `docs/STEP_07_REPORT.md`.

## Revalidation technique du 29/12/2026

- `uv --cache-dir .cache/uv-codex run pytest` : **98 passed**.
- `uv --cache-dir .cache/uv-codex run ruff check .` : **OK**.
- `uv --cache-dir .cache/uv-codex run mypy .` : **OK**, aucun problème dans 74 fichiers source.
- Cette revalidation a corrigé un nom de variable réutilisé avec un type incompatible dans l'interface et deux appels de scripts de reprise qui ne correspondaient plus à la signature du calcul de hash. Elle ne modifie pas les résultats scientifiques.
- **G3 levée par dispense de périmètre selon B15**, pas par réussite du seuil; le F1 réel reste non mesuré.

## Arrêt de l'étape

Le rapport initial demandait d'attendre le jeu humain. La décision ultérieure B15 dispense ce PFA de ce jeu; G3 est levée par décision, sans revendication de performance.

## Démonstration synthétique du calcul des métriques

À la demande de l'utilisateur, ajout de 30 fiches entièrement fictives dans `evaluation/reference/demo_synthetic_30.jsonl` et de prédictions synthétiques correspondantes dans `evaluation/predictions/demo_synthetic_30.jsonl`, avec quatre erreurs contrôlées. La commande du calculateur s'exécute et écrit `evaluation/results/demo_synthetic_metrics.json` (F1 micro synthétique : 0,9766). Ce résultat vérifie uniquement le format et le calcul ; il ne mesure pas l'extraction du modèle et ne change pas le statut de G3.

## Décision humaine de poursuite

Le 29/12/2026, l'utilisateur a demandé de poursuivre les autres étapes. La poursuite est autorisée avec G3 levée par dispense; cette décision ne valide ni les annotations ni la qualité d'extraction.


## Décision de périmètre PFA (29/12/2026)

Décision explicite de l'utilisateur : ne pas constituer le jeu de 30 annotations humaines,
car le livrable est une démonstration logicielle de PFA. Cette décision utilise la branche
? décision humaine documentée ? de G3. **G3 est levée par dispense de périmètre, pas par
réussite de performance.** Le F1 réel reste non mesuré. Les métriques synthétiques
n'appuient aucune conclusion sur la qualité du modèle. La vérification des preuves et le
statut `unverified` des gaps restent inchangés.

Les sections antérieures qui demandaient d'attendre le jeu humain décrivent l'ancien
périmètre et sont remplacées par cette décision datée.
