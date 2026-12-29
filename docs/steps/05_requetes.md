# Étape 5 — Agent de planification des requêtes

## But

Transformer un sujet en stratégie de recherche PubMed transparente, modifiable et approuvée par la personne qui mène la revue.

## Fonctionnement

1. Le modèle reçoit le sujet et le prompt versionné `prompts/query_planner/v1.md`.
2. Sa réponse JSON est validée par `QueryDraft` : mots-clés, candidats MeSH et structure PICO.
3. Chaque candidat MeSH est vérifié par recherche exacte auprès du service NLM. Seuls les descripteurs confirmés sont ajoutés à la requête. Les candidats rejetés restent visibles dans le plan.
4. L'agent combine les mots-clés et MeSH vérifiés, applique les filtres par défaut (depuis 2015, anglais/français, types d'étude privilégiés), puis demande à PubMed le nombre de résultats.
5. Le CLI permet d'accepter, modifier ou rejeter le plan. Une modification relance la vérification MeSH et la recherche. Seul un plan accepté et avec au moins un résultat peut être sauvegardé.

## Utilisation

```powershell
uv run python -m autoresearch.query --topic "SGLT2 inhibitors and hospitalizations in heart failure"
```

Le mode `mock` permet les tests et le développement, mais pour générer des propositions pertinentes en interaction, configurer un fournisseur LLM dans `.env`.

## Fichiers importants

`autoresearch/query_agent.py`, `autoresearch/query.py`, `prompts/query_planner/v1.md`, `tests/test_query_agent.py` et `tests/fixtures/query_agent/`.

## Validation et limites

Cinq requêtes de test ont eu des réponses PubMed capturées et un terme MeSH Heart Failure vérifié. Les comptes de résultats changent dans le temps. Le rapport associé est [STEP_05_REPORT.md](../STEP_05_REPORT.md).
