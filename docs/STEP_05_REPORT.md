# Etape 5 - Agent Requete

## Fait

- Ajout du prompt versionne `query-planner-v1` et d'un schema Pydantic `QueryDraft` pour la sortie JSON du LLM.
- Ajout de la verification des descripteurs MeSH par correspondance exacte avec le service NLM; les candidats rejetes restent visibles et ne sont jamais inserees dans la requete PubMed.
- Ajout de la construction de requetes PubMed avec le groupe MeSH combine aux mots-cles du sujet, publication depuis 2015, anglais/francais et types d'etudes privilegies.
- Ajout de la verification du nombre de resultats PubMed pour chaque plan.
- Ajout d'un CLI interactif accepter/modifier/rejeter. Une modification re-verifie les MeSH et relance la requete; seul un plan accepte avec resultats peut etre enregistre.
- Cinq sujets B13.2 ont des reponses NLM MeSH et PubMed archivees dans `tests/fixtures/query_agent/`.

## Criteres d'acceptation

- **OK** - Cinq sujets de test produisent des resultats PubMed reels : HFpEF **851**, SGLT2/hospitalisations **775**, insuffisance cardiaque chez la femme **824**, telemonitoring/readmission **25**, sujet age/fragilite **422**. Preuve : `live_plans.json` et les cinq fichiers ESearch XML.
- **OK** - Le descripteur MeSH inclus est confirme par le service exact NLM : `Heart Failure`, identifiant `D006333`; test hors ligne compare le libelle et l'URI au resultat MeSH capture.
- **OK** - Un candidat MeSH inconnu est exclu de la requete et signale dans `unverified_mesh_candidates`.
- **OK** - Sortie LLM validee par Pydantic; le test d'echec JSON declenche `InvalidLLMOutput` apres les reprises R6.
- **OK** - La CLI propose accepter, modifier ou rejeter; seuls les plans acceptes avec au moins un resultat PubMed peuvent etre sauvegardes.

## Tests

- `python -m pytest`: **36 passed**.
- `ruff check .`: **OK**.
- `mypy .`: **OK**, sans erreur.
- Couverture: non mesuree.

## Decisions prises

- Le prompt est versionne dans `prompts/query_planner/v1.md`.
- Les MeSH sont verifies par libelle exact sur le service officiel NLM; aucune proposition non validee n'entre dans la recherche.
- Les requetes utilisent les filtres par defaut de B13.3, et une recherche sans resultat ne peut pas etre acceptee dans le CLI.
- Les fixtures utilisent des sorties de brouillon deterministes pour les tests; les appels MeSH/PubMed archives sont reels. Un LLM configure est requis pour une generation interactive hors test.

## Questions ouvertes

- Aucune question bloquante pour cette etape. La validation clinique des criteres reste a faire avec l'encadrant.

## Risques constates

- Les comptes PubMed evoluent; les fixtures figent les preuves de test mais pas l'index courant.
- Le fournisseur LLM par defaut est `mock`; un fournisseur/model configure est necessaire pour obtenir des brouillons interactifs utiles.
- Le CI distant reste non verifie, aucun remote Git n'etant configure.

## Prochaine etape proposee

Etape 6 - Agent Extraction et jeu de reference, en attente de validation humaine.
