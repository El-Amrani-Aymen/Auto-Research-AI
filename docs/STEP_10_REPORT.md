# Étape 10 — Agent Gap

## Fait

- Ajout d'une analyse des limitations et pistes futures extraites, qui exige une citation exacte issue du chunk d'origine.
- Regroupement déterministe des formulations identiques et lexicalement proches, avec conservation des citations exactes de chaque source ; plusieurs passages d'un même document ne valent qu'une preuve.
- Ajout d'un callback de recherche négative qui consigne la requête, les bases interrogées, le nombre de résultats et la date UTC.
- Un gap est marqué `verified` uniquement avec deux articles distincts cités et une recherche exécutée, datée, avec zéro résultat ; sinon il reste `unverified`.
- Ajout de distributions descriptives par population, intervention, outcome, pays, contexte, âge et répartition par sexe.

## Critères d'acceptation

- **OK** — aucun gap sans deux citations distinctes et recherche négative datée ne peut être `verified`.
- **OK** — le test synthétique au gap connu le retrouve ; les tests couvrent aussi recherches positives, absence de recherche, citations manquantes et deux passages issus d'un seul article.
- **PARTIEL** — un seuil lexical conservateur regroupe certaines paraphrases proches ; il ne détecte pas une équivalence sémantique générale et n'a pas été calibré sur un corpus médical annoté.
- **PARTIEL** — le module reçoit la recherche négative par callback ; son branchement à une recherche réelle multi-source est au pipeline de bout en bout.
- **PARTIEL** — les scores sont heuristiques (D-027) ; aucune pondération n'a été calibrée par un expert.

## Tests

- `pytest`: **60 passed / 60**.
- `ruff check autoresearch tests`: OK.
- `mypy .`: OK, aucun problème dans 53 fichiers source.
- Couverture non mesurée ; tests hors réseau.

## Décisions prises

- Voir D-027. Les scores ne doivent pas être présentés comme une mesure validée de nouveauté, faisabilité ou impact.
- Une recherche négative n'est valable que pour les bases indiquées et à l'heure enregistrée.

## Questions ouvertes et risques

- Faire valider la taxonomie des gaps et les poids par un encadrant.
- Le score lexical et son seuil sont provisoires ; des paraphrases plus éloignées peuvent rester séparées ou être mal regroupées.
- Un résultat nul sur une requête mal formulée n'est pas une preuve d'absence universelle ; le rapport en conserve la requête et les bases.

## Prochaine étape

Étape 11 — propositions PICO et intégration du parcours candidat thèse, recherche documentaire, preuves, gaps et rapport.


## Ex?cution sur la vraie th?se ? 22 d?cembre 2026

- L?extracteur a retenu les formulations explicites de limites et perspectives avec leurs citations exactes. La th?se contient notamment des pistes sur les cohortes multicentriques, les crit?res standardis?s et des registres d?di?s; deux articles ind?pendants signalent aussi le manque de preuves concluantes pour les traitements sp?cifiques du ventricule droit.
- L?agent a produit **9 candidats non v?rifi?s**, dont un soutenu par deux documents distincts. La requ?te n?gative cibl?e a ?t? ex?cut?e sur PubMed, Europe PMC et OpenAlex pour ce candidat; elle a renvoy? **33 039 r?sultats**, donc elle ne prouve pas l?absence d??tudes.
- Aucun candidat n?est marqu? `verified` et aucune probl?matique PICO n?est propos?e. Les autres pistes reposent sur une seule source et restent non v?rifi?es.

## B8 ? R?sultat de l??tape 10

**Partiel.** Le syst?me fait maintenant ressortir des pistes de recherche sourc?es, dont une corrobor?e par deux articles, mais il n?a pas ?tabli leur nouveaut?. La requ?te doit ?tre resserr?e et le r?sultat relu par l?encadrant avant de g?n?rer une proposition de th?se. G5 n?est pas valid?e sur ce run r?el.
