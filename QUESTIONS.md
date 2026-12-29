# Questions ouvertes

Ces questions proviennent des points explicitement à confirmer dans le cahier des charges. Les décisions de domaine sont requises avant la collecte et le jeu de référence ; les autres peuvent être confirmées aux étapes indiquées.

1. **Sous-domaine du benchmark provisoire** - RESOLU : insuffisance cardiaque pour contenir le jeu de référence ; l'application accepte les sujets couvrant toute la cardiologie.
2. **Sujets de test** — valider avec l’encadrant les cinq sujets d’insuffisance cardiaque de la section B13.2, ou fournir une liste révisée.
3. **Validation clinique** — qui (cardiologue ou encadrant clinique) pourra valider les gaps et problématiques aux étapes 10 et 14 ?
4. **Dépôt distant / CI verte** — quel dépôt GitHub doit recevoir ce workspace pour que la CI soit exécutée et vérifiée ? Aucun remote n’est configuré dans le dépôt local.
5. **Échelle des scores de gaps** — confirmer avec l’encadrant l’échelle et les pondérations de nouveauté, faisabilité, impact et niveau de preuve avant l’étape 10. Le schéma ne force pas une échelle tant qu’elle n’est pas décidée.
6. **Évaluation de l'extraction** - RÉSOLU POUR LE PFA : l'utilisateur dispense le jeu humain de 30 documents. Le jeu synthétique teste uniquement le calcul; le F1 réel reste non mesuré et ne sera pas revendiqué. Une évaluation complète pourrait ajouter des annotations humaines plus tard.
7. **Accès automatisé à Toubk@l** — l'automatisation de la collecte des thèses marocaines requiert une autorisation préalable selon les conditions d'utilisation consultées le 25 novembre 2026. En attendant, l'application traite les PDF/URL fournis individuellement et utilise HAL/TEL pour la recherche automatisée.
8. **Revue sémantique du run Qwen3** — le test de bout en bout du 21 décembre a validé les identifiants et les citations exactes de 8 affirmations, mais une affirmation parle de réadmission à 30 jours alors que sa citation porte sur 180 jours. Un encadrant doit réviser les affirmations avant leur réutilisation ; aucune mesure de fidélité sémantique n'est revendiquée.
9. **Validation d'un cas réel** — `these387-25.pdf` a été fourni et analysé. La fiche candidate est partielle mais sans aucun champ ni preuve; 17 fiches sont partielles et 4 échouent. Aucun gap/proposition n'a été validé. Il faut rendre l'extraction utile, puis faire relire les affirmations et gaps par l'encadrant avant toute conclusion.
10. **Sources et métadonnées du cas réel** — Europe PMC a répondu HTTP 404, HAL/TEL n'a retourné aucune thèse, et les métadonnées PDF indiquent un sujet différent de celui imprimé sur la couverture. Le run a utilisé le titre de couverture; vérifier le dépôt/source de ce PDF et réessayer les connecteurs avant d'évaluer la couverture documentaire.
