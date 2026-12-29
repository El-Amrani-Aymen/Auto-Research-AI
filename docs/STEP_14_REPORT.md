# Étape 14 — Évaluation et documentation finale

## Fait

- Ajout de `evaluation/results/summary.json` et d'un README qui distinguent résultats mesurés, fixtures synthétiques et champs non évalués.
- Mesure de la couverture sur nettoyage/dédoublonnage, extraction et vérification ; rapport JSON conservé dans `evaluation/results/coverage.json`.
- Le manifeste de chaque exécution consigne maintenant la durée et le nombre d'appels au fournisseur LLM ; le compteur est vérifié par les tests de cache, de reprise JSON et de workflow.
- Le workflow de bout en bout vérifie désormais l'extraction structurée d'une thèse antérieure et l'utilisation de son chunk cité parmi les preuves d'une lacune.
- Le détecteur de lacunes regroupe maintenant certaines formulations lexicalement proches, conserve leurs citations originales et inclut les variantes dans la recherche négative ; les tests vérifient qu'une formulation proche est détectée et qu'une formulation sans rapport n'est pas fusionnée.
- Le pipeline principal peut consommer un plan de recherche humainement accepté : le test d'intégration confirme l'usage de la requête PubMed, et le contrat API vérifie l'acceptation et la correspondance du sujet.
- Documentation des limites d'évaluation, des accès aux sources, du workflow thèse candidate, des exports, de l'authentification et des commandes de démarrage.
- Le benchmark de récupération reste la fixture de 10 questions synthétiques ; les tests du vérificateur détectent 20/20 sorties volontairement corrompues, sans prétention de performance sur des données médicales réelles.
- Le 21 décembre 2026, exécution complète du workflow avec Qwen3 4B Instruct via Ollama local, sur le PDF de test fictif de 7 pages. Les exports Markdown, Word, PDF, BibTeX et JSON ont été produits sous `data/runs/20261216T082400Z-c77ac0e9/`.
- Le run a collecté 10 notices PubMed et 10 OpenAlex ; HAL/TEL a renvoyé 0 thèse. Europe PMC a répondu HTTP 503 après réessais. Les données ont été collectées le 16 décembre 2026 puis reprises via checkpoint.
- Résultat : 21 fiches d'extraction (0 complète, 17 partielles, 4 rejetées), 8 thèmes et 8 affirmations. Le contrôle déterministe des `chunk_id` et citations exactes a accepté les 8 affirmations sans erreur d'intégrité.
- Le pipeline n'a trouvé aucun gap vérifié et n'a donc généré aucune proposition de thèse. Une vérification sémantique manuelle a repéré une affirmation sur les réadmissions à 30 jours appuyée par une citation qui porte sur 180 jours ; le contrôle automatique ne vérifie pas l'implication sémantique.
- Une note de revue sémantique a été ajoutée aux exports Markdown, Word, PDF et JSON du run ; elle avertit explicitement le lecteur de cet écart.
- Le 21 décembre, run complet sur `these387-25.pdf`, vraie thèse médicale de 257 pages (254 pages avec texte extractible). Le titre de la couverture traite de l'insuffisance cardiaque droite ; les métadonnées internes du PDF indiquent un autre sujet. Le run utilise le titre de couverture.
- Les connecteurs ont rapporté 10 notices PubMed et 10 OpenAlex, 0 thèse HAL/TEL et une erreur HTTP 404 pour Europe PMC. Après reprise, le run a 17 fiches partielles et 4 en échec. La fiche candidate est déclarée partielle mais contient zéro champ extrait et zéro preuve.
- La synthèse a produit 4 affirmations dont les identifiants de passages et les citations exactes passent le contrôle déterministe. L'audit manuel a cependant trouvé une affirmation présentée comme un résultat de corrélation alors que la citation dit que la relation est mal comprise et formule une étude visant à l'examiner. Une note explicative a été ajoutée au Markdown, Word, PDF et JSON.
- Aucun gap vérifié ni aucune proposition de thèse n'a été produit sur ce run. Cette absence ne prouve pas l'absence de lacune dans la littérature.

## Critères d'acceptation

- **OK (tests logiciels)** — **82/82 tests passent** hors réseau.
- **OK** — Ruff et mypy ne signalent aucune erreur dans les fichiers contrôlés.
- **OK** — couverture combinée des modules critiques : **91,49 %** (nettoyage 93,67 %, extraction 86,36 %, vérification 91,04 %), au-dessus du seuil de code de 70 %.
- **PARTIEL** — le tableau LLM seul / RAG / multi-agents est versionné et un run local réel est maintenant consigné. Ce run utilise un PDF candidat fictif et ne dispose pas de références annotées ; précision, rappel, fidélité sémantique, latence généralisable et coût restent `null`.
- **PARTIEL** — la chaîne de bout en bout s'exécute, mais l'extraction n'a produit aucune fiche complète et aucun gap vérifié ou proposition. Une affirmation de synthèse contient un décalage entre 30 jours et la citation de 180 jours ; les affirmations doivent être relues par un expert.
- **PARTIEL** — le run sur la vraie thèse a également terminé, mais sa fiche d'extraction a échoué; 15 fiches d'articles sont partielles et Europe PMC a échoué. Les 4 affirmations ont des citations exactes, mais l'audit sémantique a repéré une conclusion que la source ne présente pas comme un résultat.
- **PFA : jeu humain dispensé par B15** — le F1 réel reste non mesuré. La validation experte des gaps et les essais avec 5–10 utilisateurs sont des critères distincts encore ouverts.
- **NON VÉRIFIÉ** — le build Docker ne pouvait pas se lancer, car le moteur Docker local n'était pas démarré.

## Commandes et preuves

- `pytest --cov=autoresearch.cleaning --cov=autoresearch.extraction --cov=autoresearch.verification ... --cov-fail-under=70` : 82 passés, couverture totale 91,49 % (dernier relevé antérieur ; les tests et outils statiques n'ont pas été relancés pendant cette validation).
- `ruff check .` : dernier relevé antérieur OK, non relancé pendant cette validation.
- `mypy .` : dernier relevé antérieur OK, non relancé pendant cette validation.
- `docker compose config --quiet` : OK ; `docker compose build` : moteur absent (`docker_engine` pipe Windows indisponible).
- `python data/resume_qwen3_32k.py` : code de sortie 0 ; fichiers exportés dans `data/runs/20261216T082400Z-c77ac0e9/`. Manifeste : 352,90 s et 87 appels fournisseur cumulés sur les reprises checkpointées.
- `python data/resume_these387_real.py` : code de sortie 0 ; fichiers exportés dans `data/runs/20261221T101124Z-e9301105/`. Manifeste final : 524,1 s et 78 appels fournisseur cumulés sur les reprises checkpointées.

## Décisions, risques et statut des barrières

- D-031 documente `pytest-cov==7.1.0`.
- D-035 fixe une limite de 4 096 tokens pour la synthèse et deux reprises après rejet d'une preuve, avec les `chunk_id` autorisés fournis au modèle. Le vérificateur continue de bloquer toute citation invalide.
- D-036 limite la synthèse aux 12 passages les plus pertinents (6 de la thèse et 6 de la littérature au maximum) et 30 000 caractères ; le rapport de run doit être lu comme une synthèse ciblée.
- G3 et G4 ne sont pas déclarées validées sur des données métier : fixtures synthétiques uniquement.
- G5 a passé un run de démonstration bout en bout avec checkpoint et exports, mais la validation sur des thèses candidates réelles et plusieurs sujets reste ouverte.
- G6 reste ouverte pour la validation experte, l'étude utilisateur et le build/runtime Docker.

## Questions ouvertes et risques constatés

- Faire relire les 8 affirmations de synthèse ; le test a révélé au moins une confusion entre une mesure à 30 jours et une source à 180 jours.
- Fournir un véritable PDF candidat et un jeu de 30 documents annoté humainement pour mesurer extraction et fidélité.
- Rendre l'extraction de la thèse candidate utile : le statut est partiel mais aucun champ ni preuve n'a été extrait. Reprendre l'analyse avant d'évaluer gaps et propositions.
- Répéter la collecte Europe PMC après l'erreur 404 ; la couverture des thèses reste limitée à HAL/TEL et à des documents fournis individuellement.
- Aucun gap ni proposition n'a été produit lors de ce run ; l'absence de gap dans cet échantillon ne signifie pas qu'il n'existe pas de lacune scientifique.

## Prochaine étape proposée — en attente de validation humaine

Faire examiner le rapport de run et ses citations par l'encadrant, puis répéter l'évaluation avec une vraie thèse candidate et des documents annotés. G6 ne sera clôturée qu'après cette revue, l'étude utilisateur et la vérification Docker.

## Remise

Les deux runs de bout en bout sont terminés et leurs exports sont disponibles. L'étape 14 reste partielle au regard de l'acceptation scientifique et utilisateur : le run réel n'a pas extrait la thèse candidate, une affirmation n'est pas soutenue sémantiquement, aucun gap n'a été vérifié, et les validations experte/utilisateur/Docker restent ouvertes. G6 demeure ouverte. Reprendre après correction de l'extraction et revue humaine.

## Mise ? jour ? gaps sur la vraie th?se (22 d?cembre 2026)

- L?agent a produit neuf candidats de gap non v?rifi?s ? partir des perspectives de la th?se et de limitations/pistes explicites des articles. Un candidat sur les traitements sp?cifiques de l?insuffisance cardiaque droite a deux sources ind?pendantes.
- La recherche n?gative compl?te sur PubMed, Europe PMC et OpenAlex a renvoy? 33 039 r?sultats pour ce candidat. La nouveaut? n?est pas ?tablie; aucun gap `verified` ni sujet PICO n?est pr?sent?.
- **B8 ?tape 10 : partiel, remis pour validation humaine.** Il faut pr?ciser davantage la population, l?intervention et le r?sultat recherch?s, puis faire relire la question et les preuves par l?encadrant.


## Décision PFA sur l'annotation humaine (29/12/2026)

Le jeu de 30 annotations humaines est dispensé pour cette démonstration selon B15.
Les mentions antérieures de son absence décrivent une limite de mesure, pas une action
bloquant la démonstration. Le F1 réel reste non mesuré. Les tests utilisateurs, la
validation experte des gaps et le contrôle Docker propre/hors ligne sont des points
séparés, toujours nécessaires pour revendiquer une évaluation complète.
