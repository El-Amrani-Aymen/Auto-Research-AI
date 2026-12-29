# Étape 11 — Parcours de recherche et propositions de thèse

## Fait

- Ajout d'un connecteur HAL utilisant la réponse réelle vérifiée de l'API de recherche, filtrée sur `docType_s:THESE`; les résultats gardent les URL de notice et document.
- Import d'un PDF candidat par texte natif, en chunks traçables par page ; PDF image seul, chiffré ou sans texte exploitable est signalé (OCR non installé).
- Import du texte intégral d'une thèse HAL seulement sur les domaines HAL autorisés ; repli sur son résumé quand le PDF est absent ou inaccessible.
- Ajout d'une extraction par lots pour les thèses longues, d'une recherche des articles dans PubMed, Europe PMC et OpenAlex, de la synthèse, de la vérification, des lacunes et des suggestions PICO.
- Les propositions exigent au moins un gap vérifié, 3 à 5 questions, les quatre éléments PICO et des références parmi les preuves du gap ; sinon le système explique qu'il ne peut pas proposer de sujets étayés.
- Ajout de l'interface de commande `python -m autoresearch.run --thesis ...`, et d'exports JSON, Markdown, Word, PDF et BibTeX.
- Chaque rapport énumère les sources consultées, les notices de thèses, les erreurs de collecte, les preuves et l'avertissement de non-conseil clinique.
- Le manifeste enregistre maintenant la durée totale et le nombre d'invocations du fournisseur LLM, y compris les tentatives de correction et en excluant les réponses servies depuis le cache.
- Les notices de thèses antérieures avec résumé et les textes intégraux importés sont maintenant également passés par l'agent d'extraction ; un test d'intégration confirme qu'une preuve issue d'une thèse antérieure contribue à la lacune, aux côtés des publications.
- Ajout d'un checkpoint JSON validé après la collecte, après chaque document extrait, après extraction et après synthèse. La reprise contrôle une empreinte de la thèse, du sujet, des limites, des sources, du modèle et des prompts, puis évite de recalculer les phases conservées. Une interruption pendant la collecte initiale doit encore relancer cette collecte.
- La CLI propose `--interactive-approval` : elle affiche les notices, fiches d'extraction et preuves, puis la synthèse avec ses citations ; un refus garde un checkpoint reprenable.
- Un plan `QueryPlan` accepté par la commande interactive `autoresearch.query` peut maintenant accompagner l'exécution : sa requête vérifiée est utilisée pour PubMed, ses mots-clés/PICO/MeSH sont consignés au résultat et au rapport, et l'API/UI accepte aussi le JSON approuvé.

## Critères d'acceptation

- **OK (intégration hors réseau)** — un test complet produit des articles, une lacune vérifiée, trois questions PICO, des références vérifiées simulées et les cinq exports.
- **OK (API HAL)** — la route, la forme Solr `response.docs`, les champs `title_s`, `abstract_s`, `halId_s`, `uri_s`, `fileMain_s`, `docType_s`, et le filtre `THESE` ont été confrontés à un appel réel le 25 novembre 2026 ; un extrait expurgé des champs non nécessaires est dans `tests/fixtures/hal/search_cardiologie.json`.
- **OK** — l'import d'un PDF textuel fournit les passages par page ; l'URL du fichier HAL est limitée à des hôtes HAL explicitement autorisés.
- **OK (fonctionnalités)** — la CLI peut attendre une approbation humaine après collecte, extraction ou synthèse, et reprendre depuis le checkpoint correspondant ; un test simule une pause après extraction et confirme qu'elle n'est pas répétée.
- **OK (intégration de requête)** — le test de bout en bout fournit un plan accepté, vérifie qu'il pilote la recherche PubMed et que le rapport le conserve ; l'API rejette les plans non acceptés ou dont le sujet diffère.
- **PARTIEL (validation métier)** — l'essai de reprise utilise des fixtures synthétiques ; son comportement doit encore être évalué sur des thèses réelles.
- **PARTIEL** — les propositions de test et les scores de gap utilisent des fixtures synthétiques ; aucun encadrant n'a validé les sujets ou leur faisabilité clinique.
- **PARTIEL** — HAL/TEL est la seule recherche automatisée de thèses ; Toubk@l et les autres dépôts doivent être apportés par l'utilisateur tant que l'accès automatisé n'est pas autorisé.

## Tests

- `pytest`: **74 passed / 74**.
- `ruff check .`: OK.
- `mypy .`: OK, aucun problème dans 61 fichiers source.
- Tests automatiques hors réseau ; l'appel HAL réel est une vérification de schéma ponctuelle, pas un test automatisé.
- Couverture non mesurée.

## Décisions

- D-028 documente `python-docx==1.2.0` et `reportlab==5.1.1`; D-029 documente le workflow de thèse candidate.
- Le pipeline accepte tout sujet fourni, la cardiologie reste le périmètre MVP d'évaluation convenu dans B13.

## Questions ouvertes et risques

- OCR reste désactivé. Le checkpoint/reprise et l'approbation humaine sont implémentés dans la CLI ; leur utilité sur des thèses réelles reste à évaluer.
- Les rapports issus de sources réelles dépendent du fournisseur LLM configuré ; `mock` sert uniquement aux tests.
- Les gaps et questions proposées ne sont pas une preuve de nouveauté universelle. Ils nécessitent une revue de l'encadrant et de la littérature complète.

## Prochaine étape

Étape 12 — API et interface utilisateur pour déposer la thèse candidate et consulter les résultats sans CLI.


## Mise ? jour sur la th?se r?elle ? 22 d?cembre 2026

- Une extraction automatis?e a ?t? relanc?e sur trois chunks s?lectionn?s dans les sections m?thode et r?sultats de `these387-25.pdf`. Six champs ont ?t? conserv?s et valid?s par citations exactes : objectif, population, effectif, ?ge, r?partition par sexe et contexte de soins.
- La fiche est **partielle** : elle ne couvre pas les 254 pages avec texte extractible. L?absence d?un champ dans cette fiche ne d?montre pas son absence dans la th?se.
- Le service Ollama a r?pondu apr?s red?marrage ; l?ex?cution finale a termin? et les exports ont ?t? r?g?n?r?s dans `data/runs/20261221T101124Z-e9301105/`.
- Les autres cartes du run sont 15 partielles additionnelles et 5 en ?chec. La synth?se conserve quatre affirmations, dont une reste ? contr?ler sur le plan s?mantique. Aucun gap v?rifi? ni sujet PICO n?a ?t? produit.

## B8 ? R?sultat de l??tape 11

**Partiel, extraction automatis?e op?rationnelle sur passages cibl?s.** La sortie de la th?se candidate est Pydantic-valid?e et ses six preuves sont des citations exactes reli?es ? leurs chunks. La couverture int?grale, l?analyse scientifique des gaps et la validation par l?encadrant restent ouvertes. L??tape est remise pour revue humaine avant de poursuivre l?acceptation du parcours complet.
