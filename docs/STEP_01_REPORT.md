# Étape 1 — Fondations

## Fait

- Configuration typée Pydantic Settings, secrets masqués et paramètres de cache, base, LLM et HTTP.
- Journalisation JSON avec masquage des champs sensibles.
- Contrats Pydantic de B4 ; chaque champ extrait non nul exige une preuve, et un gap vérifié exige deux preuves.
- SQLite avec SQLAlchemy 2.x, modèle de manifeste et migration Alembic réversible.
- Interface LLM, adaptateurs OpenAI-compatible et Ollama, `MockLLM`, validation JSON avec deux tentatives de correction au maximum.
- Cache disque pour les réponses LLM et les réponses HTTP GET ; budget de tokens par exécution.
- Client HTTP commun avec User-Agent, e-mail de contact optionnel, limite de débit, timeout et réessais exponentiels pour les erreurs temporaires.
- Dépendances applicatives épinglées dans `pyproject.toml` et `uv.lock`.

## Critères d’acceptation

| Critère | Résultat | Preuve |
|---|---|---|
| Configuration, contrats, clients et cache implémentés | OK | Modules sous `autoresearch/` ; verrouillage validé par `uv lock --check`. |
| Tests unitaires du cache et du budget | OK | `pytest` : cache LLM et HTTP, budget dépassé avant appel et réutilisation de cache testés. |
| Limitation de débit et réessais HTTP | OK | `pytest` : intervalle contrôlé avec horloge simulée, réessais 429/503 sans réseau. |
| `MockLLM` retourne un JSON validé | OK | `pytest` : sortie validée par Pydantic et appel répété servi depuis le cache. |
| Migration appliquée et annulée | OK | `pytest` : `upgrade head`, table présente, `downgrade base`, table applicative retirée. |
| Ruff | OK | `ruff check .` : tous les contrôles passent. |
| mypy | OK | `mypy .` : aucun problème dans 22 fichiers source. |
| pre-commit et détection de clés privées | OK | Tous les hooks passent sur les fichiers de l’étape. |
| CI distante verte (barrière G1) | NON VÉRIFIÉ | Aucun remote GitHub n’est configuré. Les mêmes commandes qualité passent localement. |

## Tests

14/14 tests passent. Couverture non mesurée ; `pytest-cov` n’a pas été ajouté.

## Décisions prises

- Dépendances applicatives : Pydantic v2, pydantic-settings, SQLAlchemy 2.x et Alembic, épinglés (D-006).
- Client HTTP fondé sur `urllib` et transport injectable, sans dépendance HTTP supplémentaire (D-007).
- Adapters LLM séparés, mode `mock` par défaut, sans appel réseau pendant les tests (D-008).
- Contrats rejettent les champs extraits sans preuve et les gaps `verified` avec moins de deux preuves (D-009).
- Les scores de gaps restent des nombres sans échelle imposée ; la règle sera fixée avec l’encadrant avant l’étape 10.

## Questions ouvertes

- Choisir le sous-domaine de cardiologie avant l’étape 2 ; le cahier propose l’insuffisance cardiaque.
- Fournir l’URL du dépôt GitHub pour vérifier la barrière G1 sur la CI distante.
- Valider plus tard les sujets de test, le validateur clinique, le seuil F1 et l’échelle des scores (voir `QUESTIONS.md`).
- Les adaptateurs fournisseurs sont testés avec des transports simulés ; aucun appel réel n’a été fait, faute de modèle/URL/clé configurés. Les clés, si nécessaires, doivent rester dans `.env`.

## Risques constatés

- La barrière G1 ne peut pas être déclarée verte sans résultat CI distant.
- La compatibilité réelle d’un endpoint OpenAI-compatible dépend du fournisseur et du modèle choisis ; elle devra être confirmée avant de l’utiliser.

## Prochaine étape proposée

Étape 2 — connecteur PubMed, après validation humaine de cette étape et de la barrière G1. Le sous-domaine doit être confirmé avant de préparer les requêtes et le corpus de référence.
