# Étape 3 — Connecteurs Europe PMC et OpenAlex

## But

Ajouter deux sources bibliographiques en conservant une interface de collecte uniforme et un format de sortie commun.

## Contrat partagé

`autoresearch/connectors/base.py` définit le contrat de connecteur et le résultat de recherche. PubMed, Europe PMC et OpenAlex exposent les mêmes opérations conceptuelles : rechercher, puis récupérer des notices normalisées en `Article`.

## Europe PMC

Le connecteur interroge les services REST de recherche et de notice Core. Il conserve des identifiants qualifiés par source et mappe les informations disponibles, notamment les liens vers le texte intégral ouvert et la licence. Ces métadonnées restent nulles ou absentes quand la source ne les fournit pas ; elles ne sont pas déduites.

## OpenAlex

Le connecteur interroge l'API Works. L'abstract peut être fourni sous la forme d'un index inversé ; le connecteur reconstitue le texte à partir des positions de chaque terme. Les URL d'accès ouvert et licence sont prises dans la meilleure localisation disponible lorsque la notice l'indique.

## Utilisation

```powershell
uv run python -m autoresearch.search --source europepmc --query "heart failure"
uv run python -m autoresearch.search --source openalex --query "heart failure"
```

## Fichiers importants

`autoresearch/connectors/base.py`, `autoresearch/connectors/europepmc.py`, `autoresearch/connectors/openalex.py` et `tests/test_connectors_contract.py`.

Les tests utilisent une réponse simulée et partagent le contrat testé avec PubMed. L'existence d'un lien de texte intégral n'autorise pas automatiquement la réutilisation du contenu : vérifier la licence retournée. Rapport associé : [STEP_03_REPORT.md](../STEP_03_REPORT.md).
