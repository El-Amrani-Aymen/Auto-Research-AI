# AGENTS.md — AutoResearch

Projet : système multi-agents d’aide à la revue de littérature médicale et à la détection de lacunes de recherche.

## Source de vérité

Lire `docs/SPEC.md` (Parties A et B). En cas de conflit entre les deux parties, la Partie B prime.

## Règles

- Travailler une étape à la fois selon B5. À la fin de chaque étape, produire le rapport B8 puis s’arrêter pour validation humaine.
- Ne rien inventer sur les API externes : consulter la documentation officielle ou tester l’appel réel avant d’écrire un parseur.
- Toute sortie LLM est validée par un schéma Pydantic. Toute affirmation possède une preuve (`chunk_id` et citation exacte).
- Tests sans réseau, avec fixtures et `MockLLM`. Aucun secret dans Git.
- Justifier toute nouvelle dépendance dans `docs/DECISIONS.md` et épingler sa version.
- Aucune fonctionnalité hors MVP avant la validation de la barrière G5.
- Aucune sortie ne constitue un conseil clinique.

## Commandes

```text
uv sync --extra dev
uv run pytest
uv run ruff check .
uv run mypy .
```
