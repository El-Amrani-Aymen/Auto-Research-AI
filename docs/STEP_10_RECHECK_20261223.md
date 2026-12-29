# Étape 10 — Agent Gap — recontrôle du 23 décembre 2026

## Résultat concret sur la thèse du candidat

La thèse décrit une étude rétrospective descriptive de 43 patients, menée dans le service de cardiologie de l’hôpital Hassan II d’Agadir entre juin 2021 et mai 2023 (chunk de méthode, page 50).

Elle formule aussi la lacune suivante :

> Il persiste un manque d’études épidémiologiques prospectives de grande envergure spécifiquement consacrées à l’insuffisance cardiaque droite, en particulier dans les populations générales.

La thèse précise que les données sur l’incidence, la prévalence, les facteurs de risque et l’évolution naturelle restent limitées ou parcellaires (pages 157 et 209). Elle propose des études multicentriques avec des critères diagnostiques standardisés et des registres dédiés (page 210).

**Piste de recherche dégagée :** mieux caractériser l’insuffisance cardiaque droite dans des populations générales au moyen d’une étude prospective multicentrique, avec des définitions harmonisées et un recueil des données épidémiologiques et de l’évolution. C’est une piste issue de la thèse, pas une revendication d’originalité.

Les passages sont reliés à leurs chunks et citations exactes. Plusieurs passages de cette même thèse restent **une seule source indépendante**. Le candidat reste donc non vérifié tant qu’une recherche bibliographique complète ne confirme pas qu’aucune étude pertinente ne répond déjà à cette question.

## Changements réalisés

- Les passages de perspectives et de lacunes explicites sont récupérés et conservés comme preuves verbatim.
- Les formulations proches sur l’épidémiologie de l’insuffisance cardiaque droite sont regroupées pour éviter de présenter plusieurs formulations du même constat comme des lacunes distinctes.
- Une lacune explicitement formulée dans la thèse apparaît comme « Thesis-stated research gap candidate » dans les résultats.
- La recherche négative est déclenchée pour cette piste, mais elle ne peut pas la vérifier avec une seule source.
- Le filtre géographique n’est ajouté que si la formulation de la lacune est elle-même nationale ou rattachée à un pays. Le contexte marocain de la thèse ne restreint donc pas par défaut une question épidémiologique générale.
- Les articles publiés à partir de la cohorte candidate sont exclus du décompte des preuves indépendantes lorsque l’effectif et le lieu concordent. Ce comportement est couvert par un test.

## Critères d’acceptation B5 — étape 10

- **OK** — le validateur interdit le statut « verified » sans au moins deux preuves et une recherche négative complète, datée et sans résultat lexical.
- **OK** — le test de lacune connue retrouve la piste épidémiologique exprimée en français et vérifie que sa citation est conservée.
- **OK** — les passages d’une même thèse ne sont pas comptés comme plusieurs sources indépendantes.
- **OK** — la distribution descriptive des champs extraits est produite par l’analyse.
- **PARTIEL** — la recherche bibliographique réelle avec la nouvelle requête de cette piste n’a pas été relancée. Le lancement complet a été bloqué avant exécution par la limite d’utilisation de Codex ; ce blocage ne vient pas du code. Aucun résultat de cette recherche mise à jour n’est donc revendiqué.

## Vérifications

- pytest : **95 passed**.
- ruff check . : **OK**.
- mypy . : **OK**, 74 fichiers source.

Le test complet utilise des mocks et n’effectue pas d’appels réseau. La validité scientifique de la nouveauté n’est pas établie par ces tests.

## Conclusion B8

**Étape 10 : critères logiciels satisfaits ; validation de nouveauté sur la thèse réelle encore partielle.** Le système fait ressortir une piste concrète, traçable et exploitable. Il ne l’étiquette pas comme une lacune nouvelle sans examen de la littérature actualisée.

La barrière G5 se situe après l’étape 11. Avant de commencer l’étape 11, la piste affichée et les critères de statut « verified » doivent être relus et validés humainement selon B1.