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
- **NON OK** — F1 réel non mesuré : le jeu humain de 30 articles exigé par B12/B13 n'a pas été fourni et aucun jeu annoté n'existe dans le dépôt. Les tests unitaires du calculateur ne constituent pas une évaluation du modèle.
- **NON OK / en attente** — le seuil de F1 sur les champs clés doit être fixé avec l'encadrant (proposition B5 : 0,70). Aucune validation experte n'a été fournie.

## Tests

- `pytest` (répertoire temporaire Windows externe au dépôt) : **41 passed / 41**.
- `ruff check .` : **OK**.
- `mypy .` : **OK**, aucun problème dans 41 fichiers source.
- Couverture : non mesurée.
- `git diff --check` : OK.

## Décisions prises

- Voir D-020 dans `docs/DECISIONS.md` : champs cardiologiques ajoutés à `ExtractionCard`; les preuves sont validées par citation exacte; les scores exigent un jeu annoté vérifié.
- Les valeurs sont comparées après normalisation Unicode, casse et espaces; les champs liste sont comparés comme ensembles d'éléments exacts. Les résultats de cette métrique doivent être interprétés avec l'encadrant.

## Questions ouvertes

- Fournir 30 articles annotés humainement depuis une revue systématique ou méta-analyse récente sur l'insuffisance cardiaque, au format JSONL défini dans `evaluation/reference/README.md`.
- Confirmer avec l'encadrant le seuil minimal F1 proposé de 0,70 sur les champs clés.
- Questions consignées dans `QUESTIONS.md`.

## Risques constatés

- Sans données de référence, ni la performance d'extraction ni la barrière G3 ne peuvent être déclarées satisfaisantes. Aucune annotation ni score n'a été inventé.
- Le parsing PMC couvre les sections JATS `<sec>` et leurs paragraphes directs; tableaux, figures, suppléments et mises en page PMC atypiques ne sont pas encore traités.
- L'appel LLM réel n'a pas été évalué; les tests utilisent `MockLLM` et des fixtures.

## Prochaine étape proposée

Rester à l'étape 6 jusqu'à réception des annotations et accord expert sur le seuil. Ensuite, produire les métriques versionnées et réévaluer G3. Étape 7 non commencée, en attente de validation humaine.
