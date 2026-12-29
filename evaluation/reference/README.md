# Jeu de référence de l’extraction

## Choix retenu pour le PFA

Le jeu de 30 annotations humaines est dispensé pour cette démonstration selon la décision B15 de `docs/SPEC.md`. Le parcours normal de l’application n’en a pas besoin. Le F1 d’extraction réelle reste **non mesuré**.

## Démonstration logicielle

`demo_synthetic_30.jsonl` contient 30 fiches entièrement fictives. Le fichier de prédictions correspondant comporte quatre erreurs contrôlées. Ces fichiers vérifient le format JSONL et le calculateur de métriques ; ils ne représentent pas des articles médicaux et ne mesurent pas la qualité du modèle.

```powershell
uv run python -m autoresearch.extraction_metrics `
  --reference evaluation/reference/demo_synthetic_30.jsonl `
  --predictions evaluation/predictions/demo_synthetic_30.jsonl `
  --output evaluation/results/demo_synthetic_metrics.json
```

Le résultat est dans `evaluation/results/demo_synthetic_metrics.json`. Le F1 micro synthétique de 0,9766 est uniquement un résultat de démonstration du calcul ; il ne constitue pas une mesure de performance médicale.

## Évaluation scientifique ultérieure (facultative pour ce PFA)

Pour mesurer le F1 réel plus tard, fournir un JSONL UTF-8 avec une `ExtractionCard` par document et un `article_id` stable et unique. Pour chaque valeur non nulle, ajouter une preuve exacte (`field`, `chunk_id`, `quote`). Les valeurs absentes restent `null` ou des listes vides. Les champs sont définis dans `autoresearch.models.ExtractionCard`.

Après annotation humaine et génération des prédictions, utiliser :

```text
python -m autoresearch.extraction_metrics --reference evaluation/reference/heart_failure_30.jsonl --predictions evaluation/predictions/heart_failure_30.jsonl --output evaluation/results/extraction_step_06.json
```

Le script calcule précision, rappel et F1 par champ ainsi qu’en micro-moyenne. Le seuil ne doit être revendiqué qu’après vérification des annotations et accord de l’encadrant.
