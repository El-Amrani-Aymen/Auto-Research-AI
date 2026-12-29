# Étape 8 — Agent de synthèse ancrée

## Fait

- Ajout du prompt versionné `synthesis-v1` et d'un agent qui synthétise les seuls passages fournis.
- Validation Pydantic des thèmes, affirmations et preuves ; chaque citation doit référencer un `chunk_id` fourni et une sous-chaîne exacte du passage.
- Rendu thématique avec références numérotées et citations verbatim ; corpus vide rendu en mode « preuves insuffisantes ».
- Les passages sont explicitement traités comme données non fiables afin d'ignorer les instructions présentes dans les documents.

## Critères d'acceptation

- **OK** — les sorties sont validées par le schéma `SynthesisResult`.
- **OK** — les citations exactes présentes dans le corpus sont rendues avec une référence.
- **OK** — les fausses citations et les identifiants inconnus sont rejetés.
- **OK** — un corpus vide ne déclenche pas d'appel LLM et indique l'insuffisance des preuves.
- **NON MESURÉ** — le regroupement thématique n'a pas été évalué sur un corpus biomédical annoté.

## Tests

- `pytest`: **50 passed / 50**.
- `mypy .`: **OK**.
- `ruff check .`: les deux lignes longues de test ont été corrigées après le premier contrôle ; le contrôle final est à effectuer avec l'étape 9.
- Couverture non mesurée. Tests hors réseau avec `MockLLM`.

## Décisions prises

- Chaque affirmation doit rester traçable à au moins un chunk exact, conformément à R1.
- Aucun contenu médical externe n'est ajouté par le modèle ; l'absence de preuve est déclarée.

## Questions ouvertes et risques

- Qualité des thèmes et des synthèses à évaluer par un encadrant sur un corpus réel.
- Le rendu numérote les articles et cite les passages ; il ne prouve pas à lui seul la validité scientifique de l'interprétation.

## Prochaine étape

Étape 9 — vérificateur indépendant des citations et des références.
