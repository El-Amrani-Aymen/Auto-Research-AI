# AutoResearch — explication simple du projet

## 1. Le projet en une phrase

AutoResearch est un assistant de recherche académique : on lui donne une thèse candidate et un sujet, il recherche des articles et des thèses antérieures, organise les informations avec leurs sources, puis aide à repérer des **lacunes possibles** et des pistes de recherche.

Il ne décide pas si une thèse est originale, ne remplace pas l’encadrant et ne donne aucun conseil clinique.

## 2. Comment l’expliquer simplement à l’oral

> « Mon projet automatise une partie du travail préparatoire d’une revue de littérature. À partir du sujet d’une thèse candidate, il interroge plusieurs bases scientifiques et un dépôt de thèses, rassemble les notices, extrait des informations en conservant les citations exactes, puis prépare une synthèse et des pistes à discuter avec l’encadrant. Le système est conçu pour montrer d’où viennent ses affirmations. Il reste un outil d’aide : les résultats doivent être vérifiés par une personne. »

### Version très courte

> « AutoResearch aide à passer d’un sujet de thèse à une revue organisée de travaux antérieurs et à des pistes de recherche appuyées par des sources. »

## 3. Pourquoi ce projet est utile

Pour préparer une thèse, il faut souvent reformuler plusieurs requêtes et consulter plusieurs services. Les notices n’ont pas toutes les mêmes champs, et les thèses ne se trouvent pas toutes dans un dépôt unique. Il faut ensuite lire les documents, extraire leurs méthodes et résultats, comparer les limites et garder les références.

AutoResearch vise à réunir ces opérations dans un même parcours. Il fournit un point de départ organisé et des preuves consultables ; il ne garantit pas que toute la littérature a été trouvée.

## 4. Le fonctionnement, étape par étape

### Étape A — Fournir le point de départ

L’utilisateur dépose un PDF de thèse candidate et donne son titre. Il peut aussi préciser le sujet de recherche. Le PDF doit contenir du texte sélectionnable : l’OCR n’est pas installé dans le projet.

### Étape B — Préparer une recherche contrôlée

Le système peut proposer des mots-clés et des termes MeSH. Les MeSH sont vérifiés auprès du service de la National Library of Medicine. L’utilisateur doit examiner et accepter le plan avant qu’il pilote la recherche PubMed. Cela aide à éviter qu’un terme inventé par le modèle soit utilisé comme descripteur validé.

### Étape C — Chercher des travaux

Le workflow interroge :

- **PubMed** pour des publications biomédicales,
- **Europe PMC** pour des publications et métadonnées associées,
- **OpenAlex** pour des notices de travaux scientifiques,
- **HAL/TEL** pour des thèses accessibles dans ce dépôt.

Chaque base a sa couverture, son format et ses champs disponibles. Toubk@l et les dépôts non branchés ne sont pas aspirés automatiquement ; un document peut être apporté séparément si son obtention est autorisée.

### Étape D — Nettoyer et organiser les résultats

Les notices sont converties vers un modèle commun. Le programme cherche les doublons par DOI ou PMID, puis utilise des critères prudents sur les titres. Il peut filtrer les notices et leur attribuer un classement déterministe. Le classement actuel utilise un baseline lexical : il n’équivaut pas à la compréhension d’un spécialiste.

### Étape E — Extraire les informations avec leurs preuves

Les documents sont découpés en passages appelés *chunks*. L’agent d’extraction peut remplir des champs comme la population, l’intervention, le comparateur, les résultats, les limites ou la taille de l’échantillon. Chaque valeur renseignée doit pointer vers un passage et une citation exacte.

### Étape F — Synthétiser et vérifier

Le système retrouve des passages pertinents dans son index, produit une synthèse à partir de ces passages et vérifie que les citations indiquées existent bien dans le corpus. Une citation exacte permet de retrouver le texte source ; elle ne garantit pas, à elle seule, que son interprétation soit correcte.

### Étape G — Repérer des lacunes possibles

Le système peut rapprocher des limites formulées dans les articles et enregistrer une recherche complémentaire. Selon le contrat logiciel, un gap ne peut être marqué « vérifié » que si plusieurs documents distincts l’étayent et qu’une recherche négative datée, complète et sans résultat est enregistrée. Même dans ce cas, le résultat n’est pas une preuve d’originalité : la requête et les bases consultées ont une portée limitée.

### Étape H — Préparer des pistes et livrer un rapport

Lorsque les preuves satisfont les critères du système, il peut proposer des questions structurées en PICO : Population, Intervention, Comparateur et Outcome (résultat). Sinon, il doit signaler que les preuves ne suffisent pas. Le résultat peut être exporté en JSON, Markdown, Word, PDF et BibTeX.

## 5. Schéma de présentation

```text
Thèse candidate / sujet
          ↓
Plan de recherche contrôlé et accepté
          ↓
HAL/TEL + PubMed + Europe PMC + OpenAlex
          ↓
Nettoyage, dédoublonnage et classement
          ↓
Passages + extraction avec citations exactes
          ↓
Recherche de preuves + synthèse vérifiée
          ↓
Lacunes possibles + pistes PICO si les preuves suffisent
          ↓
Rapport et exports, à relire avec l’encadrant
```

## 6. Ce qui a été implémenté et ce qui reste à évaluer

### Implémenté dans le dépôt

- Les connecteurs PubMed, Europe PMC, OpenAlex et HAL/TEL,
- le nettoyage et le classement des notices,
- la préparation des requêtes et le contrôle MeSH,
- l’import de PDF textuels, l’extraction, l’indexation et la synthèse avec preuves,
- les contrôles de citations, les règles de détection de lacunes et la génération PICO,
- le workflow de bout en bout, les checkpoints, l’API FastAPI, l’interface Streamlit et les exports.

### Mesuré sur des données de test synthétiques

Le dernier rapport d’étape indique 82 tests logiciels réussis et 91,49 % de couverture combinée des modules critiques mesurés. Le benchmark RAG atteint 10/10 passages attendus dans le top 5 sur dix questions synthétiques. Le vérificateur détecte 20/20 sorties de test volontairement corrompues. Ces valeurs décrivent les tests du logiciel, pas sa performance médicale sur de vrais articles.

### Vérifié sur des services réels

Une requête réelle générale a été faite à PubMed le 10 décembre 2026 : la recherche `cardiology[Title/Abstract]` a annoncé 62 806 résultats et cinq notices ont été récupérées. Cela prouve que ce connecteur a communiqué avec PubMed pour cet essai. Cela ne valide pas une analyse complète de thèse. Les rapports de développement documentent également une vérification réelle de l’API HAL et des réponses réelles archivées pour des tests hors réseau.

### Encore à faire

- Exécuter le workflow complet sur un vrai PDF de thèse candidate,
- remplacer `LLM_PROVIDER=mock` par un fournisseur et un modèle réels pour l’analyse,
- constituer et annoter les 30 documents prévus, puis mesurer précision, rappel et F1,
- faire relire des extractions et des lacunes possibles par l’encadrant ou un expert,
- réaliser l’étude utilisateur prévue,
- construire et démarrer les conteneurs Docker, et vérifier la CI distante si un dépôt distant est configuré.

## 7. Glossaire pour la présentation

| Terme | Explication simple |
|---|---|
| API | Interface qui permet à deux programmes de communiquer. |
| Chunk | Petit passage découpé dans un article ou une thèse, avec un identifiant. |
| DOI / PMID | Identifiants utilisés pour retrouver une publication scientifique. |
| MeSH | Vocabulaire contrôlé de la NLM pour indexer et rechercher la littérature biomédicale. |
| LLM | Modèle de langage utilisé pour proposer une extraction ou une synthèse structurée. |
| MockLLM / `mock` | Simulateur employé pour tester le logiciel sans faire appel à un vrai modèle. |
| RAG | Méthode qui retrouve d’abord des passages dans un corpus, puis les fournit au modèle comme contexte. |
| PICO | Cadre de formulation d’une question : Population, Intervention, Comparateur, Outcome. |
| Fixture | Réponse d’exemple conservée dans le dépôt afin de tester le code sans réseau. |
| F1 | Mesure qui combine précision et rappel ; elle nécessite des réponses de référence annotées pour être interprétable. |

---

# Fichiers du projet et rôles

Cette partie présente les fichiers utiles pour comprendre, lancer, maintenir et évaluer AutoResearch. Les secrets locaux ne sont pas documentés ni listés. Les fichiers de données produits pendant une exécution se trouvent sous `data/` et sont ignorés par Git.

## A. Fichiers à la racine

| Fichier | Rôle |
|---|---|
| `README.md` | Guide de démarrage, configuration, CLI, interface et limites. |
| `AGENTS.md` | Règles de travail du dépôt : source de vérité, tests, preuves, dépendances et validation par étape. |
| `pyproject.toml` | Métadonnées Python, dépendances directes, extras et configuration des outils. |
| `uv.lock` | Versions exactes résolues des dépendances pour rendre l’environnement reproductible. |
| `.env.example` | Exemple de paramètres d’environnement ; sert de modèle sans contenir les valeurs secrètes réelles. |
| `.gitignore` | Fichiers locaux et sorties à ne pas enregistrer dans Git, dont configurations secrètes et données d’exécution. |
| `.pre-commit-config.yaml` | Configure les contrôles automatiques avant commit : espaces, fin de fichier, formats YAML/TOML, conflits, clés privées et Ruff. |
| `.dockerignore` | Fichiers exclus du contexte envoyé à Docker, notamment `.env`, caches et environnement virtuel. |
| `Dockerfile` | Décrit la construction de l’image du service API. |
| `docker-compose.yml` | Décrit les services API et Streamlit, leurs ports et volumes locaux. |
| `alembic.ini` | Configuration de l’outil de migration de la base SQL. |
| `QUESTIONS.md` | Questions de périmètre et validations encore à obtenir. |
| `data/.gitkeep` | Garde le répertoire `data/` vide dans Git ; les sorties réelles sont locales. |
| `pfa_etape_10_et_11.pdf` | Document PDF de suivi des étapes 10 et 11. |
| `rapport_pfa_until_step_14.pdf` | Rapport PDF disponible dans le dépôt, couvrant le projet jusqu’à l’étape 14. |
| `Resume_Cahier_Charges_AutoResearch.pdf` | Résumé PDF du cahier des charges. |
| `Resume_Cahier_Charges_AutoResearch vf.pdf` | Autre version PDF du résumé du cahier des charges. |

## B. Package `autoresearch/` — cœur du logiciel

### Workflow et configuration

| Fichier | Rôle |
|---|---|
| `autoresearch/__init__.py` | Marque le répertoire comme package Python. |
| `autoresearch/settings.py` | Charge et valide la configuration, dont fournisseur LLM, NCBI, cache et limites. |
| `autoresearch/models.py` | Contrats Pydantic communs : articles, chunks, preuves, fiches d’extraction, gaps, PICO et manifestes. |
| `autoresearch/app_factory.py` | Assemble les connecteurs, clients et agents pour construire le workflow configuré. |
| `autoresearch/workflow.py` | Orchestre le parcours complet candidat → collecte → extraction → synthèse → gaps → propositions → rapport ; gère aussi checkpoints et reprise. |
| `autoresearch/run.py` | Point d’entrée CLI pour lancer un workflow sur une thèse candidate. |
| `autoresearch/search.py` | Point d’entrée CLI pour interroger séparément PubMed, Europe PMC ou OpenAlex. |
| `autoresearch/query.py` | CLI interactive pour créer, modifier, accepter ou rejeter un plan de recherche. |
| `autoresearch/query_agent.py` | Schémas du plan, vérification MeSH et construction de la requête PubMed. |
| `autoresearch/budget.py` | Limite le budget de tokens transmis au LLM pour une exécution. |
| `autoresearch/logging_config.py` | Configure les journaux structurés et réduit l’exposition de données sensibles. |

### Connecteurs aux sources

| Fichier | Rôle |
|---|---|
| `autoresearch/connectors/__init__.py` | Initialise le package de connecteurs. |
| `autoresearch/connectors/base.py` | Définit le contrat commun de recherche et de récupération. |
| `autoresearch/connectors/pubmed.py` | Interroge PubMed via ESearch/EFetch et convertit le XML en notices normalisées. |
| `autoresearch/connectors/europepmc.py` | Recherche et récupère des notices Europe PMC, avec les liens d’accès disponibles. |
| `autoresearch/connectors/openalex.py` | Recherche des travaux OpenAlex et reconstruit notamment les résumés depuis leur index inversé. |
| `autoresearch/theses.py` | Cherche les thèses HAL/TEL, valide les notices et extrait le texte des PDF autorisés avec pypdf. |
| `autoresearch/identifiers.py` | Vérifie les DOI avec Crossref et les PMID avec PubMed lorsque les recherches d’identifiants sont utilisées. |

### Préparation, extraction et analyse

| Fichier | Rôle |
|---|---|
| `autoresearch/cleaning.py` | Nettoie, filtre, dédoublonne, fusionne et classe les notices. |
| `autoresearch/clean.py` | CLI de nettoyage et export de corpus. |
| `autoresearch/extraction.py` | Extrait des champs d’étude et valide les citations par rapport aux chunks. |
| `autoresearch/extraction_metrics.py` | Calcule précision, rappel et F1 à partir de fiches annotées fournies. |
| `autoresearch/synthesis.py` | Produit une synthèse structurée, limitée aux preuves fournies, puis son rendu Markdown. |
| `autoresearch/verification.py` | Vérifie citations, identifiants et cohérence des preuves disponibles. |
| `autoresearch/gaps.py` | Regroupe des limites proches et applique les règles prudentes de statut des lacunes possibles. |
| `autoresearch/proposals.py` | Génère et valide des questions de recherche structurées en PICO à partir de gaps vérifiés. |
| `autoresearch/reporting.py` | Exporte un résultat en JSON, Markdown, Word, PDF et BibTeX. |

### HTTP, cache, LLM et base de données

| Fichier | Rôle |
|---|---|
| `autoresearch/http/__init__.py` | Initialise le package HTTP. |
| `autoresearch/http/client.py` | Client HTTP commun : transport, timeout, reprises et limitation de débit. |
| `autoresearch/http/factory.py` | Construit le client HTTP depuis les réglages. |
| `autoresearch/cache/__init__.py` | Initialise le package de cache. |
| `autoresearch/cache/disk.py` | Cache disque des réponses réutilisables. |
| `autoresearch/llm/__init__.py` | Initialise le package de clients LLM. |
| `autoresearch/llm/client.py` | Interface commune des appels LLM, validation des sorties et comptage d’appels. |
| `autoresearch/llm/factory.py` | Sélectionne le client LLM selon la configuration. |
| `autoresearch/llm/providers.py` | Adaptateurs pour MockLLM, Ollama et endpoints compatibles OpenAI. |
| `autoresearch/db/__init__.py` | Initialise le package de base de données. |
| `autoresearch/db/base.py` | Déclare la base SQLAlchemy des modèles persistants. |
| `autoresearch/db/models.py` | Définit l’enregistrement de manifeste de run stocké en base. |
| `autoresearch/db/session.py` | Prépare le moteur SQLAlchemy et les fabriques de sessions. |

### Indexation RAG

| Fichier | Rôle |
|---|---|
| `autoresearch/rag/__init__.py` | Initialise le package RAG. |
| `autoresearch/rag/chunking.py` | Découpe le texte en passages identifiés avec chevauchement. |
| `autoresearch/rag/embeddings.py` | Définit l’interface d’embedding, le baseline lexical et le cache d’embeddings. |
| `autoresearch/rag/index.py` | Gère l’index Chroma persistant et la récupération top-k. |

## C. API et interface

| Fichier | Rôle |
|---|---|
| `api/__init__.py` | Initialise le package API. |
| `api/app.py` | Définit l’application FastAPI, l’authentification, upload PDF, runs, statuts et routes d’export. |
| `api/main.py` | Point d’entrée ASGI utilisé pour démarrer le serveur. |
| `ui/app.py` | Application Streamlit : import de thèse, sujet, plan accepté, suivi, résultats et téléchargements. |

## D. Prompts fournis au LLM

| Fichier | Rôle |
|---|---|
| `prompts/query_planner/v1.md` | Consignes de génération du brouillon de plan de recherche. |
| `prompts/extraction/v1.md` | Consignes d’extraction structurée et de citation des preuves. |
| `prompts/synthesis/v1.md` | Consignes de synthèse à partir des passages documentaires. |
| `prompts/proposals/v1.md` | Consignes pour formuler des pistes PICO à partir de lacunes admises. |

Les prompts sont des instructions versionnées : ils ne constituent pas, à eux seuls, une mesure de la qualité du modèle.

## E. Base de données et migrations

| Fichier | Rôle |
|---|---|
| `alembic/env.py` | Lie Alembic à la configuration et aux modèles de la base. |
| `alembic/script.py.mako` | Modèle utilisé pour générer de nouveaux fichiers de migration. |
| `alembic/versions/0001_run_manifests.py` | Migration initiale de la table des manifestes de run. |

## F. Tests automatisés

| Fichier | Rôle |
|---|---|
| `tests/test_api.py` | Contrôle les contrats de l’API, l’authentification, l’upload, les statuts et exports. |
| `tests/test_cleaning.py` | Vérifie dédoublonnage, filtres, classement et exports de corpus. |
| `tests/test_connectors_contract.py` | Vérifie le contrat commun suivi par les connecteurs bibliographiques. |
| `tests/test_extraction.py` | Vérifie les champs extraits, les preuves et les citations exactes. |
| `tests/test_foundations.py` | Vérifie configuration, cache, client HTTP, contrats et composants de base. |
| `tests/test_gaps.py` | Vérifie les règles qui séparent les gaps vérifiés des non vérifiés. |
| `tests/test_proposals.py` | Vérifie les propositions PICO et leur relation aux gaps. |
| `tests/test_pubmed.py` | Vérifie le parsing et les appels simulés PubMed. |
| `tests/test_query_agent.py` | Vérifie plan de recherche, MeSH, approbation et requêtes. |
| `tests/test_rag.py` | Vérifie chunking, embeddings, persistance et récupération. |
| `tests/test_smoke.py` | Vérifie que les métadonnées Python identifient le package attendu `autoresearch-pfa`. |
| `tests/test_synthesis.py` | Vérifie les sorties de synthèse et les citations utilisées. |
| `tests/test_theses.py` | Vérifie les réponses HAL et l’import PDF textuel. |
| `tests/test_verification.py` | Vérifie les références, chunks et cas de sorties incorrectes. |
| `tests/test_workflow.py` | Vérifie l’orchestration, les checkpoints et le parcours de bout en bout simulé. |

## G. Jeux d’essai conservés dans `tests/fixtures/`

Les fixtures fournissent des réponses ou corpus stables afin que les tests n’aient pas à appeler Internet à chaque exécution.

| Fichier(s) | Rôle |
|---|---|
| `tests/fixtures/cleaning/known_duplicates.json` | Notices artificiellement assemblées pour contrôler fusion et séparation des doublons. |
| `tests/fixtures/hal/search_cardiologie.json` | Réponse HAL expurgée utilisée pour tester le schéma de recherche de thèses. |
| `tests/fixtures/pubmed/queries.json` | Liste des sujets des réponses PubMed capturées. |
| `tests/fixtures/pubmed/esearch_*.xml` | Réponses ESearch archivées pour les sujets cardiaques, incluant insuffisance cardiaque, fibrillation atriale, maladie coronaire, infarctus, cardiomyopathie, maladie valvulaire, cardiopathie congénitale, réadaptation, syndrome coronarien aigu et hypertension résistante ; `esearch_sample.xml` sert de cas générique. |
| `tests/fixtures/pubmed/efetch_*.xml` | Notices EFetch correspondantes, plus `efetch_sample.xml`, pour tester le parseur XML. |
| `tests/fixtures/query_agent/five_topics.json` | Définit les cinq thèmes d’essai du planificateur. |
| `tests/fixtures/query_agent/live_plans.json` | Plans et réponses de recherche archivés pour les tests du planificateur. |
| `tests/fixtures/query_agent/mesh_heart_failure.json` | Réponse MeSH archivée pour le terme Heart Failure. |
| `tests/fixtures/query_agent/esearch_*.xml` | Réponses PubMed archivées pour les cinq thèmes du planificateur. |
| `tests/fixtures/rag/benchmark.json` | Dix questions et passages attendus du benchmark RAG synthétique. |

Une fixture réelle archivée reste une photographie de la source à la date de capture. Elle facilite la reproductibilité, mais n’est pas la même chose qu’un nouvel appel réseau.

## H. Évaluation et documents projet

| Fichier | Rôle |
|---|---|
| `evaluation/reference/README.md` | Décrit le format du jeu de référence destiné aux annotations humaines. |
| `evaluation/results/summary.json` | Résume les résultats mesurés et les métriques non disponibles. |
| `evaluation/results/coverage.json` | Détaille la couverture des modules visés. |
| `evaluation/results/README.md` | Interprète les mesures et précise les limites d’évaluation. |
| `docs/SPEC.md` | Cahier des charges technique ; source de vérité produit dans ce dépôt. |
| `docs/ANALYSE_CAHIER_DES_CHARGES.md` | Analyse et traduction du cahier des charges en fonctionnalités et décisions. |
| `docs/DECISIONS.md` | Décisions techniques et justifications des dépendances. |
| `docs/STEP_01_REPORT.md` à `docs/STEP_14_REPORT.md` | Rapports détaillés des quatorze étapes de développement. |
| `docs/steps/README.md` | Index de la documentation détaillée des premières étapes. |
| `docs/steps/01_fondations.md` | Explication documentaire de l’étape fondations. |
| `docs/steps/02_pubmed.md` | Explication documentaire du connecteur PubMed. |
| `docs/steps/03_sources.md` | Explication des sources bibliographiques additionnelles. |
| `docs/steps/04_nettoyage.md` | Explication du nettoyage et du classement. |
| `docs/steps/05_requetes.md` | Explication de la préparation des requêtes. |
| `docs/steps/06_extraction.md` | Explication de l’extraction structurée. |
| `docs/rapport_avancement.tex` | Ancien rapport d’avancement LaTeX avec un style visuel coloré. |
| `docs/overleaf/main.tex` | Rapport PFA LaTeX autonome préparé selon les consignes de présentation fournies. |

## I. Scripts utilitaires

| Fichier | Rôle |
|---|---|
| `scripts/capture_pubmed_fixtures.py` | Outil de capture des réponses PubMed pour alimenter les fixtures. |
| `scripts/capture_query_agent_fixtures.py` | Outil de capture des réponses MeSH/PubMed utilisées par les tests du planificateur. |

## J. Les fichiers importants à retenir

Si tu dois expliquer rapidement le fonctionnement du code devant le jury, commence par ces fichiers :

1. `README.md` — comment lancer le projet,
2. `autoresearch/workflow.py` — le parcours complet,
3. `autoresearch/app_factory.py` — comment les agents et sources sont assemblés,
4. `autoresearch/theses.py` — recherche HAL/TEL et lecture du PDF candidat,
5. `autoresearch/connectors/` — collecte des articles,
6. `autoresearch/extraction.py` et `autoresearch/models.py` — extraction structurée avec preuves,
7. `autoresearch/rag/` et `autoresearch/synthesis.py` — recherche de passages et synthèse,
8. `autoresearch/gaps.py`, `autoresearch/proposals.py` et `autoresearch/verification.py` — lacunes, pistes et vérifications,
9. `api/app.py` et `ui/app.py` — API et interface,
10. `tests/test_workflow.py` et `evaluation/results/summary.json` — ce qui est testé et ce qui ne l’est pas.

## Conclusion facile à retenir

Le projet est une chaîne d’assistance documentaire. Sa valeur principale est de rassembler les sources et de rattacher les sorties à des passages consultables. Son principal point restant est de démontrer, sur une vraie thèse et avec une évaluation humaine, que les recherches et interprétations obtenues sont suffisamment pertinentes.
