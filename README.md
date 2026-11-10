# AutoResearch

AutoResearch est un outil d’aide à la revue de littérature médicale. Il collecte et analyse des publications scientifiques, produit des synthèses avec preuves vérifiables et aide à formuler des questions de recherche. Il ne fournit aucun conseil clinique.

Le MVP est limité à la cardiologie. Le sous-domaine de départ proposé dans le cahier des charges est l’insuffisance cardiaque ; ce choix reste à confirmer avant l’étape 1.

## État du projet

Le dépôt est à l’étape 0 : initialisation. La spécification complète se trouve dans [docs/SPEC.md](docs/SPEC.md), et les décisions et questions ouvertes dans [docs/DECISIONS.md](docs/DECISIONS.md) et [QUESTIONS.md](QUESTIONS.md).

## Prérequis

- Python 3.11 ou plus récent
- [uv](https://docs.astral.sh/uv/)

## Installation et commandes

```powershell
uv sync --extra dev
uv run pytest
uv run ruff check .
uv run mypy .
uv run pre-commit run --all-files
```

Créer une configuration locale en copiant `.env.example` vers `.env`. Ne jamais y mettre de secrets dans Git.

## Sources

Les articles et leurs métadonnées restent soumis aux conditions d’utilisation et licences de leurs sources. Seuls les textes intégraux en accès ouvert seront utilisés. Les sorties de l’outil sont des aides à la recherche, pas des recommandations de soins.
