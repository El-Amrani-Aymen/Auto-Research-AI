# Jeu de référence annoté

L'étape 6 attend 30 articles annotés par un humain, sélectionnés depuis une revue systématique ou méta-analyse du sous-domaine MVP (insuffisance cardiaque). Aucun fichier d'annotations humaines n'a été fourni dans le dépôt à la date du rapport d'étape. Ne pas utiliser les fixtures PubMed comme vérité terrain : elles contiennent des sources, pas des annotations expertes.

## Format

Fournir un fichier JSONL UTF-8, une `ExtractionCard` par ligne, avec `article_id` stable et unique. Pour chaque valeur non nulle, inclure une preuve exacte (`field`, `chunk_id`, `quote`). Les valeurs absentes restent `null` (ou listes vides). Les champs cardiologiques sont définis dans `autoresearch.models.ExtractionCard`.

## Mesure

Après annotation et génération des prédictions, exécuter :

```text
python -m autoresearch.extraction_metrics --reference evaluation/reference/heart_failure_30.jsonl --predictions evaluation/predictions/heart_failure_30.jsonl --output evaluation/results/extraction_step_06.json
```

Le script écrit précision, rappel et F1 par champ ainsi qu'en micro-moyenne. Comparaison normalisée Unicode, casse et espaces; les listes sont évaluées comme ensembles d'éléments exacts. Le score ne doit être interprété qu'après contrôle des annotations et accord de l'encadrant sur le seuil.
