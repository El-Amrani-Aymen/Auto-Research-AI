# Étape 7 — Embeddings, base vectorielle et récupération

## Fait

- Ajout d'une interface d'embedding remplaçable et d'un baseline lexical déterministe hors réseau (unigrammes + bigrammes par hachage).
- Ajout d'un cache d'embeddings indexé par nom du modèle et texte source.
- Ajout d'un découpage stable des textes en chunks avec recouvrement et identifiants conservés.
- Ajout d'une collection Chroma persistante, indexation par `upsert` (réindexation sans doublon), récupération top-k et filtres par métadonnées.
- Ajout d'un benchmark synthétique de dix questions ; il sert à vérifier l'API et le classement, pas à mesurer la qualité clinique ou la recherche réelle.
- Dépendances justifiées et épinglées : `chromadb==1.5.9`, `pypdf==7.1.1` (D-024). pypdf est ajouté pour préparer l'import des thèses PDF ; son intégration complète vient avec le parcours candidat.

## Critères d'acceptation

- **OK** — 10/10 passages attendus sont dans les 5 premiers résultats du jeu synthétique `tests/fixtures/rag/benchmark.json`.
- **OK** — l'index persiste après réouverture et les filtres `where` limitent les résultats aux métadonnées demandées.
- **OK** — la réindexation du même `chunk_id` met à jour le contenu et garde un seul enregistrement.
- **OK** — le cache évite le second appel à l'encodeur pour le même texte et le même modèle.
- **OK** — le découpage produit des identifiants reproductibles et des fenêtres avec recouvrement.
- **Limite** — le résultat 10/10 est obtenu sur des textes et questions synthétiques, pas sur les dix questions annotées par un encadrant que requiert un vrai benchmark métier.

## Tests

- `pytest` : **46 passed / 46**.
- `ruff check .` : **OK**.
- `mypy .` : **OK**, aucun problème dans 46 fichiers source.
- Couverture : non mesurée.

## Décisions prises

- Voir D-024 pour les dépendances épinglées et D-025 pour le baseline d'embedding.
- Le baseline ne télécharge pas de modèle et fonctionne hors réseau ; il repose sur les recouvrements lexicaux. Une implémentation d'embeddings biomédicaux peut le remplacer derrière `TextEmbedder`.

## Questions ouvertes

- Remplacer ou compléter le jeu synthétique par dix questions et passages pertinents annotés sur un corpus réel de thèses/articles.
- Mesurer la récupération après intégration de la source HAL/TEL et des thèses candidates.

## Risques constatés

- Le baseline lexical peut manquer les paraphrases, synonymes médicaux et questions multilingues.
- L'index Chroma persistant est prévu pour le développement local ; la configuration de déploiement et de sauvegarde sera traitée dans les étapes 12–13.

## Prochaine étape proposée

Étape 8 — Agent de synthèse ancrée. Exécution poursuivie sous l'autorisation générale de l'utilisateur de réaliser le projet complet.

## Intégration au workflow candidat (29/12/2026)

- Le workflow de production construit maintenant un index Chroma persistant propre à chaque run.
- Les chunks de la thèse candidate, des thèses antérieures et des articles sont indexés; la synthèse reçoit un contexte RAG borné et équilibré entre ces sources.
- Les identifiants des passages retenus et le mode de récupération sont conservés dans le checkpoint et le manifeste du run. L'intégrité des citations reste vérifiée par les contrôles existants.
- Le test de workflow utilise un index Chroma temporaire et confirme l'indexation, la présence d'un passage de la thèse candidate et la consignation du mode RAG.
- Le benchmark métier reste synthétique (10/10); aucun résultat de rappel sur un corpus annoté réel n'est revendiqué.

## Revalidation technique du 29/12/2026

- `uv --cache-dir .cache/uv-codex run pytest` : **98 passed**.
- `uv --cache-dir .cache/uv-codex run ruff check .` : **OK**.
- `uv --cache-dir .cache/uv-codex run mypy .` : **OK**, aucun problème dans 74 fichiers source.
- Le test end-to-end hors réseau de `CandidateThesisWorkflow` utilise un index Chroma temporaire et confirme le chemin RAG, la reprise du checkpoint et les identifiants de citations conservés.
- Limite : les 10 questions du benchmark restent synthétiques; l'index utilisé par le MVP est un baseline lexical haché, pas un encodeur biomédical sémantique.

## Smoke test de la factory RAG (29/12/2026)

`create_candidate_workflow` a été construit hors réseau avec le client LLM mock; le smoke test confirme que la factory d'index Chroma est bien configurée sur le workflow de production.
