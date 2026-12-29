# Étape 1 — Fondations du système

## But

Créer les contrats et services partagés afin que les composants du projet échangent des données contrôlées, réutilisent les mêmes clients réseau et puissent être testés sans accès externe.

## Fonctionnement

- `Settings` lit les options depuis l'environnement et `.env`. Les clés API ne doivent pas être enregistrées dans Git.
- Les modèles Pydantic de `autoresearch/models.py` valident les notices `Article`, les passages `Chunk`, les fiches `ExtractionCard`, les preuves et les autres objets du pipeline.
- Une valeur extraite non nulle doit avoir au moins une `FieldEvidence`. Un gap au statut `verified` doit avoir deux éléments de preuve ou plus.
- `LLMClient` appelle un fournisseur interchangeable, demande un JSON conforme au schéma Pydantic et réessaie au plus deux fois après une réponse invalide. `MockLLM` sert aux tests hors réseau.
- `HttpClient` unifie les appels HTTP : délai maximal, User-Agent, cache des requêtes GET, limitation de débit et reprises pour les erreurs temporaires.
- `TokenBudget` empêche l'appel LLM si le budget configuré serait dépassé. SQLAlchemy/Alembic gèrent la base SQLite et sa migration.
- La journalisation est structurée et masque les valeurs sensibles.

## Fichiers importants

`autoresearch/settings.py`, `autoresearch/models.py`, `autoresearch/llm/`, `autoresearch/http/`, `autoresearch/cache/`, `autoresearch/budget.py`, `autoresearch/logging_config.py`, `autoresearch/db/` et `alembic/`.

## Démarrage et vérifications

```powershell
uv sync --extra dev
uv run alembic upgrade head
uv run pytest
uv run ruff check .
uv run mypy .
```

## Limites et état

Les adaptateurs LLM sont couverts par des transports simulés. Il faut configurer un fournisseur, une URL et éventuellement une clé dans `.env` pour vérifier leur compatibilité réelle. Le mode `mock` est le défaut. Le rapport associé est [STEP_01_REPORT.md](../STEP_01_REPORT.md).
