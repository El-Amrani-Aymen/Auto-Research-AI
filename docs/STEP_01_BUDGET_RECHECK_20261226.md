# Étape 1 – Fondations : correction du budget LLM

## Fait

- Remplacé la réservation « un token par octet UTF-8 » par une estimation initiale plus basse.
- Après chaque réponse, ajusté le budget à l’usage annoncé par le fournisseur Ollama ou OpenAI-compatible.
- Conservé l’estimation lorsque le fournisseur ne donne pas son usage et libéré la réservation si l’appel échoue.
- Affiché un état d’échec clair dans l’interface au lieu de « Finalisation du rapport… ».
- Documenté la décision D-041 dans `docs/DECISIONS.md` ; aucune dépendance ajoutée.

## Critères d’acceptation

- **OK** — Une estimation de prompt ne compte plus un token par octet UTF-8. Preuve : test de `estimate_input_tokens` dans `tests/test_foundations.py`.
- **OK** — Les appels simulés consomment le nombre de tokens réellement annoncé, au lieu de conserver toutes les réservations maximales. Preuve : test de dix appels avec un plafond de 1 000 tokens dans `tests/test_foundations.py`.
- **OK** — Une erreur fournisseur libère la réservation correspondante. Preuve : test dédié dans `tests/test_foundations.py`.
- **OK** — Le budget continue de refuser une requête lorsque la réservation dépasse réellement le budget restant. Preuve : test existant dans `tests/test_foundations.py`.
- **OK** — L’interface nomme explicitement l’état `failed` « Analyse échouée ». Preuve : `ui/app.py`.

## Tests

- `pytest -q` : **98/98 réussis**.
- `ruff check .` : **OK**.
- `mypy .` : **OK**, 74 fichiers source.
- Couverture : non mesurée dans cette exécution.

## Décisions prises

- D-041 dans `docs/DECISIONS.md` : estimation initiale réduite et réconciliation avec l’usage rapporté par le fournisseur.

## Questions ouvertes

- Aucune question de code ouverte. Il reste à relancer l’application et à vérifier une analyse réelle avec le fournisseur configuré.

## Risques constatés

- La vérification n’a pas lancé Ollama ni une analyse réelle. Si le fournisseur ne rapporte pas son usage, le budget garde l’estimation initiale.
- Une exécution déjà en échec ne reprend pas automatiquement ; il faut lancer une nouvelle analyse après le redémarrage.

## Prochaine étape proposée

- Reconstruire/redémarrer l’API et l’interface, puis lancer une nouvelle analyse. En attente de validation humaine, conformément à B5.
