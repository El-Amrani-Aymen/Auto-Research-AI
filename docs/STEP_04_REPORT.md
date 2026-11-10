# Etape 4 - Nettoyage, deduplication, filtrage et classement

## Fait

- Ajout du dedoublonnage deterministe par DOI normalise, puis PMID, puis similarite prudente de titre.
- Ajout de la fusion de metadonnees complementaires; l'article representatif est choisi par completude, source, puis identifiant.
- Ajout des filtres par plage d'annees, langue et type d'etude.
- Ajout du classement par similarite vectorielle deterministe et regles explicites, avec details des composantes du score.
- Ajout de l'export JSON stable et de la commande `python -m autoresearch.clean`.
- Ajout d'un jeu de reference de 8 notices contenant des doublons DOI, PMID, titre et des etudes distinctes aux titres voisins.

## Criteres d'acceptation

- **OK** - Jeu connu: 8 notices deviennent 5; les doublons attendus sont fusionnes et les deux etudes distinctes sur dapagliflozine et empagliflozine restent separees (`tests/test_cleaning.py`).
- **OK** - Filtres date/annee, langue et type d'etude sont appliques et testes.
- **OK** - Classement deterministe; inverser l'ordre d'entree ne change pas les scores ni l'ordre de sortie.
- **OK** - Export JSON stable: deux exports identiques produisent les memes octets.
- **OK** - CLI de nettoyage disponible; aide verifiee avec `python -m autoresearch.clean --help`.

## Tests

- `python -m pytest`: **30 passed**.
- `ruff check .`: **OK**.
- `mypy .`: **OK**, sans erreur.
- Couverture: non mesuree.

## Decisions prises

- Les identifiants DOI et PMID priment sur les titres. Le rapprochement par titre exige au moins 6 mots, une similarite de caracteres de 0.96, un chevauchement lexical de 0.90, des annees compatibles et les memes nombres.
- Le representant d'un groupe privilegie la fiche la plus complete; les champs manquants sont completes a partir des doublons.
- Le score utilise 0.70 de similarite vectorielle, 0.20 de couverture des termes dans le titre et 0.10 pour la presence d'un resume. L'encodeur reste interchangeable.
- Les annees sont utilisees pour le filtre de date, car le contrat Article ne stocke pas de date de publication complete.

## Questions ouvertes

- Aucune question bloquante pour cette etape.

## Risques constates

- Le vecteur de mots hache est une base deterministe lexicale, pas un modele semantique biomedical pre-entraine. Le port d'un encodeur biomedical pourra ameliorer le classement apres validation du modele et de ses couts.
- Le rapprochement flou de titres reste configurable; un jeu de reference plus large sera necessaire avant une utilisation sur de grands corpus.
- Le CI distant reste non verifie, aucun remote Git n'etant configure.

## Prochaine etape proposee

Etape 5 - Agent Requete, en attente de validation humaine.
