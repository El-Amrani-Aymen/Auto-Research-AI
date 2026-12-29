# Étape 4 — Nettoyage, déduplication et classement

## But

Transformer les résultats des connecteurs en corpus dédupliqué et ordonné par pertinence, tout en gardant un export stable.

## Étapes de traitement

1. **Validation** : chaque ligne d'entrée est convertie en modèle `Article`.
2. **Déduplication** : rapprochement d'abord par DOI normalisé, puis PMID, puis titre. Le rapprochement de titres est volontairement strict : au moins six mots, similarité de caractères de 0,96, chevauchement lexical de 0,90, années compatibles et mêmes nombres.
3. **Fusion** : la notice la plus complète est choisie comme représentante et les champs manquants sont complétés avec les autres notices du groupe.
4. **Filtrage facultatif** : plage d'années, langue et type d'étude.
5. **Classement** : score déterministe combinant similarité vectorielle (70 %), couverture des termes dans le titre (20 %) et disponibilité du résumé (10 %).
6. **Export** : JSON UTF-8 stable contenant les notices classées et les nombres de notices aux étapes du traitement.

## Utilisation

```powershell
uv run python -m autoresearch.clean --input data/search-results.json --query "heart failure" --output data/cleaned-corpus.json --year-from 2015 --language eng --study-type "Randomized Controlled Trial"
```

Les filtres `--year-from`, `--year-to`, `--language` et `--study-type` sont facultatifs. Les options répétables permettent plusieurs langues ou types.

## Fichiers importants

`autoresearch/cleaning.py`, `autoresearch/clean.py`, `tests/test_cleaning.py` et `tests/fixtures/cleaning/known_duplicates.json`.

## Limites

Le classement est une base lexicale déterministe, pas un encodeur sémantique biomédical. Les doublons par titre utilisent des seuils prudents ; l'évaluation sur un corpus plus large reste souhaitable. Le filtre temporel utilise l'année, car `Article` ne stocke pas une date complète. Rapport associé : [STEP_04_REPORT.md](../STEP_04_REPORT.md).
