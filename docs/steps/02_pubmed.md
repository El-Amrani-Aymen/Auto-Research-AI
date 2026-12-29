# Étape 2 — Connecteur PubMed

## But

Rechercher les identifiants d'articles dans PubMed, récupérer les notices et les convertir en objets `Article` utilisables par les étapes suivantes.

## Fonctionnement

1. ESearch envoie la requête et retourne le nombre de résultats et les PMIDs.
2. La pagination permet de récupérer plusieurs pages jusqu'à la limite demandée.
3. EFetch récupère les notices XML, en lots, et le parseur extrait les champs disponibles : PMID, DOI, titre, résumé, auteurs, année, revue, type de publication, langue et métadonnées utiles.
4. Pydantic valide chaque notice normalisée. Les identifiants invalides et les réponses XML incorrectes sont rejetés.
5. L'outil utilise le client HTTP partagé pour ses délais, reprises, cache et limitation de débit. L'adresse de contact et la clé NCBI sont lues de la configuration locale ; la clé est facultative.

## Utilisation

```powershell
uv run python -m autoresearch.search --source pubmed --query "heart failure[Title/Abstract]"
```

La commande affiche sur la sortie standard le nombre de résultats et les notices au format JSON. Pour alimenter le nettoyage, enregistrer cette sortie dans `data/search-results.json`.

## Fichiers importants

`autoresearch/connectors/pubmed.py`, `autoresearch/search.py`, `tests/test_pubmed.py` et les captures de réponses sous `tests/fixtures/pubmed/`.

## Tests et limites

Dix recherches PubMed réelles ont été archivées sous forme de fixtures. Les tests les rejouent sans réseau. Les fixtures maintiennent les tests reproductibles, mais leurs nombres et résultats ne représentent pas l'index PubMed en temps réel. Voir [STEP_02_REPORT.md](../STEP_02_REPORT.md).
