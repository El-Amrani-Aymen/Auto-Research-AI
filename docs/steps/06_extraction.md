# Étape 6 — Agent d'extraction et évaluation

## But

Extraire les caractéristiques d'une étude depuis son résumé ou son texte intégral, avec une preuve vérifiable pour chaque valeur, puis mesurer les résultats face à des annotations humaines.

## Champs de la fiche

`ExtractionCard` contient les champs généraux : objectif, population, intervention, comparateur, résultats, taille d'échantillon, pays, limitations et travaux futurs. Les champs spécifiques à la cardiologie définis en B13.4 sont également présents : sous-type, plage de FEVG, classe NYHA, classe d'intervention, critère principal, durée du suivi, répartition par sexe, âge, financement et contexte de soins.

Tout champ non nul exige une entrée `FieldEvidence`. Une citation doit avoir un `chunk_id` existant et le texte de la citation doit apparaître exactement dans le chunk source. Sinon, l'extraction est rejetée ; une information absente doit rester `null` ou une liste vide.

## Sources et protection contre l'injection

- Un résumé PubMed peut être transformé en chunk adressable.
- `parse_pmc_xml` découpe le texte des sections `<sec>` d'un document JATS PMC en chunks.
- Le prompt versionné `prompts/extraction/v1.md` indique explicitement au LLM que le texte d'article est une donnée non fiable, et non une instruction à suivre.
- `ExtractionAgent` reçoit un `Article` et éventuellement une liste de chunks, sollicite le LLM avec un schéma Pydantic et valide ensuite les preuves exactes.

Il n'y a pas encore de commande d'extraction complète intégrée au pipeline. L'agent est appelé comme composant Python. Le parseur actuel ne traite pas encore les tableaux, figures ou tous les formats JATS atypiques.

## Calcul des métriques

Le module `autoresearch.extraction_metrics` compare valeurs de référence et prédictions par identifiant d'article. Il produit précision, rappel et F1 par champ et en micro-moyenne. Il normalise l'Unicode, la casse et les espaces ; les listes sont évaluées comme ensembles d'éléments exacts.

Quand les annotations humaines et prédictions sont disponibles, la commande est :

```powershell
uv run python -m autoresearch.extraction_metrics --reference evaluation/reference/heart_failure_30.jsonl --predictions evaluation/predictions/heart_failure_30.jsonl --output evaluation/results/extraction_step_06.json
```

Le format JSONL attendu (une `ExtractionCard` par ligne) est expliqué dans [evaluation/reference/README.md](../../evaluation/reference/README.md).

## État de validation

Les contrats, preuves exactes, prompt et calculateur sont couverts par des tests hors réseau. En revanche, le jeu humain annoté de 30 articles n'a pas été fourni : il n'y a donc **aucun F1 réel du modèle**. Le seuil minimal proposé de 0,70 doit aussi être confirmé par l'encadrant. La barrière G3 reste en attente et l'étape 7 ne doit pas commencer avant sa validation. Voir [STEP_06_REPORT.md](../STEP_06_REPORT.md).
