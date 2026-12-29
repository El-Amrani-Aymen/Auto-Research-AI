# Analyse experte du cahier des charges

## Résumé du besoin

AutoResearch vise à aider des étudiants et encadrants à explorer la littérature médicale, comparer des études et formuler des questions de recherche. Sa valeur centrale est la traçabilité des affirmations et la justification des lacunes (gaps), pas la seule collecte bibliographique. Le système doit rester une aide à la recherche, sans conseil clinique.

Le périmètre du MVP est la cardiologie. Le sous-domaine doit être fixé avant la construction du jeu de référence ; le cahier propose l’insuffisance cardiaque.

## Clarification utilisateur — 25 novembre 2026

L'utilisateur précise que le parcours attendu doit partir de la thèse d'un candidat, rechercher aussi des thèses antérieures disponibles en ligne, comparer les travaux, identifier des lacunes et proposer des sujets de thèse. Cette clarification complète le cahier : dans la copie versionnée sous `docs/SPEC.md`, les sources de collecte citées sont PubMed, Europe PMC, PMC et OpenAlex (section 9) et le modèle porte des `Article`; le document parle de proposer des problématiques de thèse à partir de la littérature, mais ne définit pas de connecteur à des dépôts de thèses. Le site source et le format d'entrée de la thèse candidate restent à préciser avant de construire cette partie.

Le jeu de 30 articles mentionné en B12/B13 est un jeu d'évaluation ponctuel avec annotations humaines, pas un lot à fournir à chaque exécution de l'application. Puisque le parcours cible inclut des thèses, il faut décider si ce jeu d'évaluation reste constitué d'articles médicaux ou s'il devient un échantillon de thèses annotées. Il ne faut pas confondre ces annotations de référence avec les documents à analyser en usage normal.

Le logiciel actuel a implémenté les connecteurs d'articles, le nettoyage, la planification PubMed et une extraction de champs. Il ne collecte pas encore de thèses en ligne et ne met pas encore en œuvre les agents de synthèse, de détection de gaps et de proposition de problématiques.

## Ce qui est bien cadré

- Un ordre de réalisation par étapes avec des barrières de validation humaines.
- Des sorties structurées et validées, avec une règle saine : valeur extraite ou `null`, jamais une supposition.
- Une exigence de preuves au niveau des affirmations, plus contrôle indépendant des citations.
- Des garde-fous contre les paywalls, les injections de prompt, les appels externes instables et les fuites de secrets.
- Un plan de repli explicite qui protège les preuves, la vérification et l’évaluation.
- Une évaluation prévue sur annotations et avec validation clinique.

## Risques de réalisation à surveiller

1. **Détection de gaps** : constater qu’un corpus ne contient pas une population ou une intervention ne prouve pas qu’aucune étude n’existe. La recherche négative doit être enregistrée avec sa requête, ses sources et sa date ; les gaps restent « non vérifiés » tant que les critères ne sont pas satisfaits.
2. **Biais du corpus** : les bases, les langues, les résumés seuls et l’accès ouvert influencent la couverture. Le rapport devra décrire le corpus et ses limites avant d’interpréter les gaps.
3. **Traçabilité des résumés** : une citation exacte tirée d’un résumé prouve seulement ce que ce résumé rapporte, pas une lecture du texte intégral ni une validation clinique.
4. **Métriques ambitieuses** : 100 % de références valides et au moins 90 % d’affirmations sourcées sont de bons objectifs, mais doivent être calculés sur un jeu défini et signaler les cas où les métadonnées n’ont pas de DOI. PMID et DOI sont des identifiants alternatifs, pas nécessairement tous deux présents.
5. **Temps de traitement** : le seuil de moins de 15 minutes pour 50 articles dépend du fournisseur LLM, de l’accès aux XML PMC, du cache et de la taille des textes. Le manifeste doit permettre de mesurer ces facteurs.
6. **Taille du projet** : la Partie A liste un grand nombre de fonctions. La Partie B réduit le risque en plaçant le MVP de bout en bout à l’étape 11 ; il faut maintenir ce gel de périmètre.

## Ordre conseillé et dépendances

L’étape 0 établit la structure et les contrôles. Les fondations de l’étape 1 doivent ensuite figer configuration, schémas, journaux, base, client LLM et cache avant les connecteurs. Le choix du sous-domaine et des sujets de test doit être confirmé suffisamment tôt pour préparer un corpus de référence cohérent, sans démarrer de collecte spécifique avant l’étape prévue.

## Décisions à obtenir de l’équipe

- Confirmer le sous-domaine cardiologique (option par défaut : insuffisance cardiaque).
- Faire valider les cinq sujets de test par l’encadrant.
- Identifier le validateur clinique pour les gaps et les problématiques.
- Fournir l’URL du dépôt distant si l’équipe attend une CI exécutée sur GitHub ; aucun remote n’est configuré localement.
- Fixer avec l’encadrant le seuil minimal d’extraction proposé (F1 0,70) à l’étape 6.
- Préciser le dépôt de thèses en ligne à interroger et le format de la thèse candidate (fichier, URL ou texte/sujet).
- Décider si le jeu d'évaluation de 30 documents reste composé d'articles ou doit représenter des thèses, conformément au parcours voulu.

## Interprétation d’exécution

La Partie B prévaut en cas de conflit et impose une seule étape par itération. Ce dépôt commence donc par l’étape 0 uniquement. La validation de l’étape et les réponses aux questions ouvertes précèdent l’étape 1.
