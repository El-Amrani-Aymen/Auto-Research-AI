# AutoResearch

## Stage 3 report

See [docs/STEP_03_REPORT.md](docs/STEP_03_REPORT.md) for connector-stage acceptance results.


AutoResearch est un outil d’aide à la revue de littérature médicale. Il collecte et analyse des publications scientifiques, produit des synthèses avec preuves vérifiables et aide à formuler des questions de recherche. Il ne fournit aucun conseil clinique.

Le MVP est limité à la cardiologie. Le sous-domaine de départ proposé dans le cahier des charges est l’insuffisance cardiaque ; ce choix reste à confirmer avant la collecte d’articles et la constitution du jeu de référence.

## État du projet

L’étape 0 est initialisée ; l’étape 1 met en place la configuration, les contrats de données, SQLite, les clients LLM/HTTP et leurs tests. La spécification complète se trouve dans [docs/SPEC.md](docs/SPEC.md), et l’analyse, les décisions et questions ouvertes dans [docs/ANALYSE_CAHIER_DES_CHARGES.md](docs/ANALYSE_CAHIER_DES_CHARGES.md), [docs/DECISIONS.md](docs/DECISIONS.md) et [QUESTIONS.md](QUESTIONS.md).

## Prérequis

- Python 3.11 ou plus récent
- [uv](https://docs.astral.sh/uv/)

## Installation et commandes

```powershell
uv sync --extra dev
uv run alembic upgrade head
uv run pytest
uv run ruff check .
uv run mypy .
uv run pre-commit run --all-files
```

Créer une configuration locale en copiant `.env.example` vers `.env`. Ne jamais y mettre de secrets dans Git.

## Sources

Les articles et leurs métadonnées restent soumis aux conditions d’utilisation et licences de leurs sources. Seuls les textes intégraux en accès ouvert seront utilisés. Les sorties de l’outil sont des aides à la recherche, pas des recommandations de soins.

## Search connectors

```powershell
python -m autoresearch.search --source pubmed --query "heart failure[Title/Abstract]"
python -m autoresearch.search --source europepmc --query "heart failure"
python -m autoresearch.search --source openalex --query "heart failure"
```

## Cleaning and corpus export

See [docs/STEP_04_REPORT.md](docs/STEP_04_REPORT.md) for step results. Example:

```powershell
python -m autoresearch.clean --input data/search-results.json --query "heart failure" --output data/cleaned-corpus.json --year-from 2015 --language eng --study-type "Randomized Controlled Trial"
```

## Query planning

Review a generated topic plan interactively; configure an LLM provider and `NCBI_EMAIL` in the local `.env` first:

```powershell
python -m autoresearch.query --topic "SGLT2 inhibitors and hospitalizations in heart failure"
```

The CLI saves only plans you accept. See [docs/STEP_05_REPORT.md](docs/STEP_05_REPORT.md).
