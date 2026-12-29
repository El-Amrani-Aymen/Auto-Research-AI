# Étape 13 — Conteneurisation et démonstration hors ligne

## Fait

- Ajout d'un `Dockerfile` qui installe les dépendances verrouillées, les polices DejaVu et lance l'API.
- Ajout de `docker-compose.yml` pour l'API et Streamlit, avec volumes locaux de données/cache, health-check et ports liés à localhost.
- Ajout de `.dockerignore` qui exclut `.env`, `.git`, `.venv`, caches et sorties d'exécution.
- Ajout dans l'interface d'un rapport synthétique entièrement fictif, lisible sans recherche réseau ni LLM.
- La configuration Compose a été validée par `docker compose config --quiet` et expose les services `api` et `ui`.
- L'audit du runtime a révélé qu'Uvicorn était appelé par Docker Compose mais absent des dépendances de production ; `uvicorn==0.54.0` a été ajouté et épinglé en D-032.
- Vérification runtime locale après correction : `uv run --no-sync uvicorn api.main:app --host 127.0.0.1 --port 8765`, puis `GET /health` a renvoyé `{"status":"ok"}` ; le serveur a été arrêté après ce contrôle.

## Critères d'acceptation

- **OK (configuration)** — Docker Compose parse sans erreur quand il utilise une configuration Docker locale accessible.
- **OK (démonstration statique)** — l'interface peut afficher `data/demo/DEMO_REPORT.md`, marqué fictif et non scientifique.
- **PARTIEL** — le serveur API démarre hors conteneur et répond au health-check ; le build et `docker compose up` restent à exécuter car Docker Desktop n'est pas démarré et le pipe Windows `docker_engine` est absent.
- **NON VÉRIFIÉ** — le démarrage sans réseau après construction d'image n'a pas pu être essayé pour la même raison.

## Tests et limites

- Validation Compose : `docker compose config --quiet` — OK.
- Runtime API local : health-check OK. Build/runtime Docker : bloqué par l'état externe du moteur, pas par une erreur de configuration observée.
- Les images nécessitent un accès réseau initial à Python/Debian et aux paquets. Une fois construites, la page de démo est statique et n'appelle pas les bases.

## Prochaine étape

Étape 14 — évaluation finale, résultats versionnés et documentation des validations expertes encore nécessaires.
