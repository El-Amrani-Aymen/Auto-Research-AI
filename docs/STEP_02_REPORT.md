# ?tape 2 ? Connecteur PubMed

## Fait

- Ajout de la recherche ESearch, de la r?cup?ration EFetch et de la conversion XML vers le sch?ma `Article`.
- Ajout de la pagination, du traitement par lots, de validations d?entr?e et d?une commande CLI.
- Enregistrement de dix couples ESearch/EFetch issus de recherches r?elles sur des pathologies cardiaques. Les tests les rejouent hors ligne.
- Les param?tres NCBI (outil, e-mail et cl? facultative) viennent de la configuration. `.env` reste local et ignor? par Git.

## Crit?res d?acceptation

- **OK** ? Dix recherches r?elles archiv?es : `tests/fixtures/pubmed/queries.json` contient dix sujets, chacun avec ses r?ponses XML.
- **OK** ? Articles des dix fixtures conformes au mod?le `Article` : test `test_ten_captured_live_pubmed_queries_have_valid_search_and_article_fixtures` et validation Pydantic lors du parsing.
- **OK** ? CLI disponible : `python -m autoresearch.search --source pubmed --query "heart failure[Title/Abstract]"`. Elle lit les param?tres NCBI depuis `.env`.
- **OK** ? Suite hors r?seau : appels simul?s ou fichiers XML locaux ; aucun test ne contacte PubMed.
- **NON V?RIFI?** ? CI distante : aucun remote Git n?est configur? dans ce checkout.

## Tests

- `python -m pytest` : **21/21 pass?s**.
- `ruff check .` : **OK**.
- `mypy .` : **OK**, aucune erreur dans 27 fichiers source.
- Couverture : non mesur?e.

## D?cisions prises

- Le connecteur utilise ESearch puis EFetch avec le client HTTP partag?, sans nouvelle d?pendance.
- Les dix sujets de fixture couvrent plusieurs pathologies cardiaques, selon la pr?f?rence de l?utilisateur. Le sous-domaine unique du MVP est l?insuffisance cardiaque, choisi par d?l?gation explicite de l?utilisateur ; les autres sujets restent des cas de test du connecteur.
- Les appels respectent la limitation de d?bit configur?e ; une cl? API NCBI reste facultative.

## Questions ouvertes

- Aucune question de p?rim?tre pour le d?marrage du MVP ; l?insuffisance cardiaque est retenue.

## Risques constat?s

- Les r?sultats PubMed changent avec le temps ; les fixtures archiv?es gardent les tests reproductibles, mais ne repr?sentent pas un index toujours ? jour.
- La CI distante ne peut pas ?tre contr?l?e tant qu?aucun remote n?est configur?.

## Prochaine ?tape propos?e

?tape 3 ? Connecteurs Europe PMC et OpenAlex, en attente de validation humaine.
