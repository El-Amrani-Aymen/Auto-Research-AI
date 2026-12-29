# AutoResearch

AutoResearch aide un étudiant à partir d'une **thèse candidate**, rechercher des travaux antérieurs, comparer les preuves et préparer des pistes de recherche. Le rapport peut proposer des questions PICO liées à des lacunes étayées.

Le parcours prévu est :

1. importer la thèse candidate en PDF et préciser son titre/sujet ;
2. chercher des thèses antérieures dans HAL/TEL et des publications dans PubMed, Europe PMC et OpenAlex ;
3. extraire les passages et informations avec des citations exactes ;
4. comparer la littérature, signaler les lacunes, les limites de couverture et les erreurs de source ;
5. proposer 3 à 5 questions PICO lorsque des lacunes vérifiées le permettent ; sinon signaler que les preuves ne suffisent pas ;
6. exporter le résultat en JSON, Markdown, Word, PDF et BibTeX.

Les sorties sont des pistes académiques, pas des conseils cliniques. HAL/TEL ne couvre pas toutes les thèses publiées. Toubk@l n'est pas aspiré automatiquement ; on peut importer un document obtenu conformément aux règles du dépôt. Les PDF scannés sans texte ne sont pas traités, car l'OCR n'est pas activé.

## Installation

Prérequis : Python 3.11+ et [uv](https://docs.astral.sh/uv/).

```powershell
uv sync --extra dev
Copy-Item .env.example .env
```

Dans `.env`, configure `API_TOKEN` avec une valeur aléatoire d'au moins 24 caractères et `NCBI_EMAIL` avec l'adresse de contact destinée aux requêtes PubMed. Les clés API restent dans `.env`, jamais dans Git. Pour des générations utiles, configure aussi un fournisseur LLM ; `LLM_PROVIDER=mock` est réservé aux tests et à la démonstration.

## Interface web locale

Dans un terminal :

```powershell
uv run uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Dans un second terminal :

```powershell
uv run streamlit run ui/app.py
```

Ouvre l'adresse locale affichée par Streamlit et dépose le PDF. L'interface détecte le titre et les mots-clés sur la première page, puis prépare un plan PubMed avec les mots-clés, les termes MeSH vérifiés et le nombre de résultats. Examine le résumé et confirme le plan avec le bouton de lancement ; aucun JSON n'est à créer ni à téléverser. Le titre et le sujet peuvent être corrigés dans les options facultatives. Les exports et données d'exécution sont écrits sous `data/`.


## Docker Compose

Après avoir configuré `.env` :

```powershell
docker compose up --build
```

L'interface est publiée sur `http://localhost:8501` et l'API sur `http://localhost:8000`, toutes deux liées à localhost. Remplace le jeton de développement avant tout partage de la machine ou du service.

## CLI

```powershell
uv run python -m autoresearch.run --thesis .\data\ma-these-candidate.pdf --title "Titre de ma thèse"
```

Pour modifier la recherche ou limiter le nombre de notices :

```powershell
uv run python -m autoresearch.run --thesis .\data\ma-these-candidate.pdf --title "Titre" --topic "cardiologie et télésurveillance" --theses-limit 10 --articles-per-source 30
```

Pour valider manuellement les résultats après la collecte, l'extraction et la synthèse :

```powershell
uv run python -m autoresearch.run --thesis .\data\ma-these-candidate.pdf --title "Titre" --interactive-approval
```

Le parcours Streamlit prépare et présente automatiquement le plan de recherche. Pour le
parcours CLI, le plan peut aussi être généré et accepté séparément :

```powershell
uv run python -m autoresearch.query --topic "cardiology" --output .\data\approved-query-plan.json
uv run python -m autoresearch.run --thesis .\data\ma-these-candidate.pdf --title "Titre" --topic "cardiology" --query-plan .\data\approved-query-plan.json
```

Le clic de confirmation dans l'interface marque le plan comme accepté et le pipeline l'utilise
pour PubMed. Europe PMC et OpenAlex continuent à utiliser le sujet détecté ou corrigé. Le plan
et sa requête sont conservés dans le résultat et le rapport.

Chaque exécution garde un checkpoint JSON dans son dossier `data/runs/...`. Après un arrêt
survenu une fois la collecte terminée, relance avec le même PDF et les mêmes options, en ajoutant
`--resume-checkpoint <chemin-vers-workflow-checkpoint.json>`. Les checkpoints contiennent
des extraits du document fourni : conserve-les dans un emplacement local protégé. Le dossier
`data/` est ignoré par Git. Si l'arrêt survient pendant la collecte initiale, aucun checkpoint
n'existe encore et il faut relancer la recherche.

Chaque exécution crée un sous-dossier unique dans `data/runs/`, avec `report.md`, `report.docx`, `report.pdf`, `references.bib` et `result.json`.

## Autres commandes utiles

```powershell
uv run python -m autoresearch.search --source pubmed --query "heart failure[Title/Abstract]"
uv run python -m autoresearch.search --source europepmc --query "heart failure"
uv run python -m autoresearch.search --source openalex --query "heart failure"
uv run python -m autoresearch.query --topic "heart failure in older adults"
```

## Qualité

```powershell
uv run pytest
uv run ruff check .
uv run mypy .
```

Les tests utilisent des fixtures, transports simulés et `MockLLM`; ils n'exécutent pas de recherches réelles. Les chiffres du benchmark synthétique ne sont pas une validation clinique ni une évaluation experte.

## Documentation et état d'évaluation

- [Cahier des charges](docs/SPEC.md) et clarification du workflow thèse candidate dans son annexe B14.
- [Analyse du cahier des charges](docs/ANALYSE_CAHIER_DES_CHARGES.md).
- Les rapports d'étapes sont sous `docs/STEP_*_REPORT.md` ; la documentation des six premières étapes est sous `docs/steps/`.
- Les décisions, questions et formats de référence se trouvent dans `docs/DECISIONS.md`, `QUESTIONS.md` et `evaluation/reference/README.md`.
- L'évaluation sur des documents annotés humainement et la revue par un cardiologue/encadrant ne sont pas encore réalisées. Aucun score expert n'est revendiqué.
