# Étape 9 — Agent vérificateur indépendant

## Fait

- Ajout de contrôles indépendants des citations de synthèse, des chunks et des fiches d'extraction.
- Ajout de contrôles de forme DOI/PMID, d'un adaptateur Crossref `/works/{doi}` et d'un adaptateur de vérification PMID par PubMed EFetch.
- Les appels d'identifiants sont injectables et testables hors réseau ; sans lookup en ligne, le rapport ne prétend pas que l'identifiant existe dans le registre externe.
- Le rapport marque explicitement qu'une relecture sémantique humaine reste requise.

## Critères d'acceptation

- **OK** — citations exactes et appartenance des chunk/article IDs vérifiées.
- **OK** — une sortie correcte de référence passe, sans faux rejet, avec des fixtures valides.
- **OK (jeu synthétique)** — 20 sorties volontairement corrompues sur 20 sont détectées (100 %). Ce jeu est construit par test et n'est pas un benchmark indépendant annoté.
- **OK** — les adaptateurs DOI et PMID sont couverts par des transports simulés ; les tests n'accèdent pas au réseau.
- **PARTIEL** — les contrôles sémantiques entre une paraphrase générée et le sens complet de sa source ne sont pas automatisables par le contrôle exact des citations.
- **PARTIEL** — la vérification en ligne des DOI/PMID n'est effectuée qu'à l'exécution si les lookups sont branchés/configurés ; aucune validation en direct n'est prétendue par les tests.

## Tests

- `pytest`: **56 passed / 56**.
- `ruff check autoresearch tests`: OK après correction du formatage.
- `mypy .`: OK, aucun problème dans 51 fichiers source.
- Couverture non mesurée ; tests hors réseau.

## Sources d'API consultées

- Crossref REST API, route Works par DOI : https://api.crossref.org/swagger-ui/index.html
- NCBI E-utilities Quick Start, EFetch par identifiants PubMed : https://www.ncbi.nlm.nih.gov/books/NBK25500/

## Décisions, limites et risques

- Voir D-026 dans `docs/DECISIONS.md`.
- La recherche d'identifiant confirme l'existence du record, pas la fidélité sémantique des affirmations.
- Le seuil 95 % du cahier est dépassé sur le petit jeu synthétique construit ; aucune généralisation à des erreurs réelles n'est revendiquée.

## Prochaine étape

Étape 10 — détection et scoring prudent des gaps à partir des preuves et de la recherche négative.
