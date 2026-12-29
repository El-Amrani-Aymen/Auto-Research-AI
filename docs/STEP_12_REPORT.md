# Étape 12 — API FastAPI et interface Streamlit

## Fait

- `POST /api/runs` reçoit un PDF et un titre ; les analyses sont exécutées en tâche de fond avec un identifiant et un statut.
- `GET /api/runs/{id}` suit l'état, `GET /result` retourne le résultat et `/reports/{format}` sert les exports autorisés.
- L'API exige un bearer token de 24 caractères ou plus, valide la signature PDF et limite l'upload à 50 Mio. Le health-check public ne renvoie aucune configuration.
- L'interface Streamlit permet d'envoyer la thèse, éditer le sujet, suivre l'exécution, afficher les sources/gaps/PICO et télécharger JSON, Markdown, Word, PDF ou BibTeX.
- Les secrets restent côté serveur. L'interface permet aussi d'ouvrir un rapport de démonstration entièrement fictif hors ligne.
- Dépendances épinglées en D-030 : FastAPI 0.165.0, Streamlit 1.67.0, HTTPX 0.28.1 (tests).

## Critères d'acceptation

- **OK** — test API : authentification, envoi PDF, statut, résultat et téléchargement.
- **OK** — mauvais token, faux PDF, format d'export inconnu et token de configuration trop court sont rejetés.
- **OK** — `GET /health` fonctionne sans authentification et n'expose aucun secret.
- **PARTIEL** — les tâches et leur historique sont en mémoire ; un redémarrage du processus efface les statuts.
- **PARTIEL** — l'API indique les états queued/running/completed/failed, mais le pourcentage n'est pas encore relié aux étapes internes du workflow.
- **PARTIEL** — aucun essai utilisateur n'a été effectué ; l'interface est couverte par lint/type et le contrat de l'API par tests.

## Tests

- `pytest`: **79 passed / 79**.
- `ruff check .`: OK.
- `mypy .`: OK, aucun problème dans 67 fichiers source.
- Couverture non mesurée à cette étape.

## Risques et décisions

- L'application écoute sur localhost dans la configuration locale ; ne l'expose pas publiquement sans TLS, gestion des comptes et stockage de sessions sécurisé.
- Voir D-030 pour les dépendances et le bearer token.

## Prochaine étape

Étape 13 — conteneurisation et lancement local avec corpus de démonstration hors ligne.
