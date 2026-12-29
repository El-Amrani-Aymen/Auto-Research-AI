AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

AutoResearch : système multi-agents pour
automatiser l'analyse de publications
scientifiques

Cahier des charges – Projet de Fin d'Année (PFA) – Version 1.0

1. Analyse de l'idée

1.1 Verdict global

L'idée est pertinente, actuelle et réalisable en un PFA, à condition de bien cadrer le
périmètre. Elle combine trois sujets très recherchés : les systèmes multi-agents LLM, le
RAG (Retrieval-Augmented Generation) et l'aide à la revue de littérature. Le public cible
(étudiants en médecine préparant une thèse) a un vrai besoin : la recherche
bibliographique est longue, et le choix d'une problématique de thèse est souvent le point
le plus difficile.

1.2 Points forts

     Besoin réel et mesurable (gain de temps, qualité de la revue de littérature).
     Valeur académique : NLP, recherche d'information, agents, évaluation.
     Démonstration facile : on entre un sujet, on obtient une synthèse et une liste de gaps.
     Sources de données ouvertes et gratuites (PubMed, Europe PMC, OpenAlex, etc.).

1.3 Points de vigilance (à traiter dès le départ)

Risque             Pourquoi c'est important                                                   Réponse proposée
Hallucinations du  En médecine, une fausse
LLM                affirmation ou une fausse                                                  Chaque affirmation doit être liée
                   référence est grave                                                        à une source vérifiable
Accès aux textes                                                                              (DOI/PMID) ; vérification
complets           Beaucoup d'articles sont                                                   automatique des citations
                   payants
                                                                                              Se limiter à l'open access (PMC,
                                                                                              Unpaywall) et aux résumés ;
                                                                                              l'indiquer clairement

                                                                                              Page 1 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

Risque             Pourquoi c'est important                                                   Réponse proposée

Notion de « gap »  Un gap n'est pas un fait mais                                              Définir une taxonomie de gaps et
floue              une inférence                                                              fournir les preuves pour chaque
                                                                                              gap
Périmètre trop large Risque de ne rien finir
                                                                                              Commencer par un domaine
Responsabilité     L'outil ne doit pas donner de                                              médical précis (ex. cardiologie
médicale           conseil clinique                                                           ou oncologie) puis généraliser

Évaluation         Un jury demandera comment                                                  Positionner l'outil comme aide à
                   mesurer la qualité                                                         la recherche, pas comme outil
                                                                                              de décision clinique

                                                                                              Prévoir un jeu de test et des
                                                                                              métriques dès le début (section
                                                                                              11)

1.4 Recommandations de positionnement

  1. Le cœur de la valeur est la détection de gaps justifiés par des preuves, pas la simple
     recherche d'articles (les outils existants font déjà ça). Mettre cette fonction au
     centre.

  2. Garder l'humain dans la boucle : l'étudiant valide, filtre et ajuste à chaque étape.
  3. Choisir une langue de travail : articles en anglais, interface et rapports au choix en

     français ou anglais.
  4. Proposer des versions du livrable : MVP (minimum viable) puis fonctions avancées si

     le temps le permet.

2. Contexte et problématique

Un étudiant en médecine qui prépare sa thèse doit : identifier les publications pertinentes
parmi des millions d'articles, les lire, les comparer, comprendre l'état de l'art, puis formuler
une question de recherche originale. Ce processus prend des semaines, demande des
compétences méthodologiques (PICO, revues systématiques) et expose à des biais
(lecture partielle, oubli d'articles clés).

Problématique du projet : Comment concevoir un système multi-agents capable de
collecter, analyser et synthétiser automatiquement la littérature médicale, puis d'identifier
des lacunes de recherche (gaps) exploitables pour formuler une problématique de thèse,

                                                                                              Page 2 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

  tout en garantissant la traçabilité des sources ?

 3. Objectifs

 3.1 Objectif général

  Réaliser une plateforme qui automatise la revue de littérature médicale et assiste la
  formulation d'une problématique de thèse grâce à une architecture multi-agents.

 3.2 Objectifs spécifiques

       OS1 : collecter automatiquement des publications depuis plusieurs bases
       scientifiques.
       OS2 : extraire des informations structurées (population, méthode, résultats, limites)
       de chaque article.
       OS3 : produire une synthèse thématique de l'état de l'art avec citations vérifiables.
       OS4 : détecter et classer des gaps de recherche avec preuves et score de pertinence.
       OS5 : proposer des questions de recherche / sujets de thèse reformulés (format
       PICO).
       OS6 : fournir une interface simple et un export du rapport (PDF/Word, BibTeX).
       OS7 : évaluer la qualité du système avec des métriques objectives.

 3.3 Critères de réussite (exemples mesurables)

       Temps de production d'une revue préliminaire : moins de 15 minutes pour 50 articles.
       Taux de références vérifiées existantes (DOI/PMID valides) : 100 %.
       Taux d'affirmations appuyées par une source : supérieur ou égal à 90 %.
       Satisfaction d'au moins 5 étudiants/enseignants testeurs : note moyenne supérieure
       ou égale à 4/5.

 4. Périmètre

 4.1 Inclus

       Recherche et collecte de publications (métadonnées, résumés, textes complets open
       access).

                                                                                                                                                                                                                                                    Page 3 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

     Analyse, résumé, extraction d'informations, détection de gaps, génération de pistes
     de problématiques.
     Interface web, export de rapport, historique des recherches.

4.2 Exclus (à écrire explicitement dans le rapport)

     Conseil clinique, diagnostic ou recommandation de traitement.
     Contournement de paywalls ou accès illégal à des articles.
     Méta-analyse statistique complète (possible en perspective).
     Application mobile native.

5. Utilisateurs cibles

Persona                 Besoin                                                                Fonctionnalité clé
Étudiant en médecine
(thèse)                 Trouver un sujet et un état de Pipeline complet + gaps
Interne / résident      l'art

Encadrant / enseignant  Revue rapide sur un sujet                                             Recherche + synthèse
                        précis
Administrateur
                        Évaluer l'originalité d'un sujet Rapport de gaps avec
                                                                     preuves

                        Gérer le système                                                      Tableau de bord, logs,
                                                                                              paramètres

6. Besoins fonctionnels

Priorité : M = indispensable (MVP), S = souhaitable, C = si le temps le permet.

ID Besoin                                                                                     Priorité

F1 Saisir un sujet en langage naturel (français ou                                            M

anglais)

F2 Reformuler la requête en mots-clés, termes MeSH M
         et format PICO

                                                                                                                      Page 4 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

ID Besoin                                                                                     Priorité
                                                                                              M
F3 Interroger PubMed, Europe PMC, OpenAlex,
         Semantic Scholar                                                                     M
                                                                                              M
F4 Dédoublonner les résultats (DOI, PMID, titre)
                                                                                              M
F5 Filtrer par date, type d'étude, langue, niveau de                                          S
         preuve
                                                                                              M
F6 Classer les articles par pertinence (score)
                                                                                              M
F7 Télécharger les textes complets open access (via                                           M
         PMC/Unpaywall)
                                                                                              S
F8 Extraire des champs structurés : objectif,                                                 M
         population, méthode, résultats, limites                                              S

F9 Générer un résumé par article                                                              M

F10 Générer une synthèse thématique globale avec                                              M
         citations
                                                                                              S
F11 Regrouper les articles par thèmes (clustering)                                            C

F12 Détecter les gaps de recherche avec preuves                                               M
                                                                                              S
F13 Scorer les gaps (nouveauté, faisabilité, impact,
         évidence)                                                                            M

F14 Proposer 3 à 5 problématiques de thèse
         reformulées (PICO)

F15 Vérifier les citations (existence, correspondance
         avec le contenu)

F16 Chat de questions-réponses sur le corpus (RAG)

F17 Visualiser la carte des thèmes / le graphe de
         citations

F18 Exporter en PDF/Word et BibTeX/RIS

F19 Sauvegarder et reprendre une session de
         recherche

F20 Validation humaine : accepter, rejeter, ajuster à
         chaque étape

                                                                                                        Page 5 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

 7. Besoins non fonctionnels

       Fiabilité : aucune référence inventée ; en cas de doute, le système répond «
       information non trouvée ».
       Traçabilité : chaque affirmation pointe vers un passage source.
       Performance : réponse de la recherche initiale en moins de 30 s ; pipeline complet
       asynchrone avec suivi de progression.
       Extensibilité : ajouter un agent ou une source sans réécrire le système.
       Reproductibilité : versions des modèles, prompts et paramètres enregistrés avec
       chaque rapport.
       Sécurité : clés API en variables d'environnement, aucune donnée patient,
       authentification des utilisateurs.
       Conformité : respect des conditions d'utilisation des API et des licences des articles ;
       mention claire « outil d'aide à la recherche, ne remplace pas l'expertise ».
       Utilisabilité : interface simple, compréhensible sans formation.
       Coût : privilégier des solutions gratuites ou à faible coût (modèles open source ou
       quotas gratuits).

 8. Architecture multi-agents

 8.1 Vue d'ensemble

  Un agent orchestrateur pilote un pipeline d'agents spécialisés. Chaque agent a une
  entrée et une sortie bien définies (JSON validé), ce qui facilite les tests et le
  remplacement d'un composant.

                                                                                                                                                                                                                                                    Page 6 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

8.2 Description des agents

Agent          Rôle            Entrée                                                         Sortie         Outils

Orchestrateur  Planifie,       Sujet de                                                       Plan           Framework d'agents
               distribue les   l'utilisateur                                                  d'exécution,
               tâches, gère                                                                   rapport final
               les erreurs et
               la validation
               humaine

Agent          Transforme le   Sujet                                                          Requêtes       LLM, vocabulaire MeSH
Requête        sujet en                                                                       par source
               requêtes
               (mots-clés,
               MeSH, PICO)

Agent          Interroge les   Requêtes                                                       Liste          API PubMed/Europe
Collecte       API et                                                                         d'articles     PMC/OpenAlex/Semantic
               récupère les                                                                   bruts          Scholar
               métadonnées
               et résumés

Agent          Dédoublonne,    Articles                                                       Corpus         Règles + similarité
Nettoyage      normalise,      bruts                                                          propre
               filtre

Agent Lecture  Récupère le     Corpus                                                         Documents      Unpaywall, PMC, parseur
               texte complet                                                                  structurés     PDF
               si open
               access, le
               découpe en
               sections

Agent          Extrait des     Documents                                                      Fiches         LLM + schéma imposé
Extraction     champs                                                                         structurées
               structurés de                                                                  (JSON)
               chaque article

                                                                                                                                  Page 7 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

Agent          Rôle               Entrée                                                      Sortie         Outils
                                                                                                             RAG + LLM
Agent          Produit            Fiches                                                      Synthèse
Synthèse       résumés et                                                                     avec
               synthèse                                                                       références
               thématique
               citée

Agent Gap      Identifie les      Fiches +                                                    Liste de       Analyse comparative,
               lacunes et les     synthèse                                                    gaps avec      LLM
               justifie                                                                       preuves

Agent          Transforme         Gaps                                                        Propositions LLM + critères
Problématique  les gaps en                                                                    de sujets
               questions de
               thèse (PICO),
               évalue la
               faisabilité

Agent          Contrôle           Tous les                                                    Rapport de     Recherche DOI/PMID,
Vérificateur   citations,         textes                                                      vérification,  comparaison texte-
               cohérence,         générés                                                     corrections    source
               hallucinations

Agent Rapport Assemble et         Résultats                                                   PDF/Word,      Génération de
                         exporte  validés                                                     BibTeX         documents

8.3 Flux de travail

  1. L'utilisateur saisit un sujet.
  2. Agent Requête propose des requêtes → validation utilisateur.
  3. Agent Collecte → Nettoyage → classement par pertinence.
  4. L'utilisateur sélectionne ou ajuste le corpus (ex. 30 à 100 articles).
  5. Agents Lecture puis Extraction.
  6. Agent Synthèse, puis Agent Gap.
  7. Agent Vérificateur contrôle les sorties ; en cas d'échec, retour à l'agent concerné

     (boucle de correction limitée à 2 ou 3 essais).
  8. Agent Problématique propose des sujets.
  9. Agent Rapport exporte.

                                                                                                                                   Page 8 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

8.4 Détection de gaps : méthode proposée

Un gap doit être défini, typé et prouvé. Taxonomie recommandée :

     Gap de population : groupe peu ou pas étudié (âge, sexe, région, comorbidité).
     Gap méthodologique : peu d'essais randomisés, petits échantillons, absence de suivi
     long terme.
     Gap de contexte géographique : peu d'études dans un pays ou une région (ex.
     Maghreb).
     Gap de résultats contradictoires : études qui se contredisent sans explication.
     Gap de limites déclarées : limites que les auteurs signalent eux-mêmes (« further
     research is needed »).
     Gap temporel : sujet peu mis à jour depuis plusieurs années.

Techniques : (1) extraction systématique des sections « limitations » et « future work » ; (2)
matrice population × intervention × résultat pour repérer les cases vides ; (3)
comparaison des résultats pour trouver les contradictions ; (4) analyse de la distribution
(années, pays, types d'étude) ; (5) vérification par recherche ciblée qu'aucune étude ne
couvre déjà le gap.

Score proposé : Score = a × Nouveauté + b × Faisabilité + c × Impact clinique + d × Solidité
des preuves (pondérations réglables, expliquées à l'utilisateur).

9. Sources de données

Source            Usage                                                                       Remarque
PubMed / NCBI E-  Référence médicale, MeSH,                                                   Respecter les limites de requêtes,
utilities         résumés                                                                     utiliser une clé API
Europe PMC        Résumés et textes complets                                                  API REST gratuite
                  open access
PubMed Central    Textes complets open access                                                 Vérifier la licence
(PMC)
OpenAlex          Métadonnées, citations,                                                     Ouvert, utile pour le graphe de
                  institutions                                                                citations
Semantic Scholar  Recommandations,                                                            Quotas à vérifier
                  embeddings, citations

                                                                                              Page 9 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

Source              Usage                                                                     Remarque
Crossref            Validation des DOI                                                        Pour l'agent Vérificateur
Unpaywall           Localiser une version open                                                Respect de l'éthique d'accès
                    access légale
medRxiv / bioRxiv   Prépublications                                                           À signaler comme non évaluées
                                                                                              par les pairs

À faire en début de projet : vérifier les conditions d'utilisation, quotas et formats actuels de
chaque API.

10. Choix techniques proposés

Couche              Option recommandée                                                        Alternatives
Langage             Python 3.11+                                                              –
Orchestration       LangGraph                                                                 CrewAI, AutoGen,
d'agents                                                                                      orchestrateur maison
LLM                 Un modèle via API (qualité) et un modèle                                  Ollama, vLLM
                    open source local (coût, confidentialité)
Embeddings          Modèle biomédical (ex. famille                                            –
                    BioBERT/PubMedBERT/SPECTER) ou
Base vectorielle    embeddings généralistes multilingues                                      pgvector
                    ChromaDB ou FAISS (simple) ; Qdrant si
Base relationnelle  montée en charge                                                          –
Parsing PDF         PostgreSQL (SQLite en prototype)                                          –
Backend             GROBID ou PyMuPDF                                                         –
                    FastAPI + tâches asynchrones
Frontend            (Celery/RQ ou tâches d'arrière-plan)                                      Gradio
                    Streamlit (rapide, idéal MVP) ; React si le
Visualisation       temps le permet                                                           –
                    Plotly, NetworkX/PyVis

                                                                                              Page 10 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

Couche       Option recommandée                                                               Alternatives

Conteneurisation Docker / docker-compose                                                      –

Suivi d'expériences MLflow ou fichiers de logs structurés                                     –

Tests        pytest, jeux de test fixes                                                       –

Versionnage  Git + GitHub, branches par fonctionnalité –

Conseil : commencer simple (Streamlit + SQLite + Chroma + un seul framework d'agents)
et n'ajouter de la complexité que si nécessaire.

11. Évaluation du système

L'évaluation est ce qui distingue un projet d'ingénieur d'une simple démo.

Composant Métriques                                                                           Méthode
                                                                                              Comparer à une revue
Recherche Précision, rappel, nDCG sur un jeu de                                               systématique publiée existante
                    requêtes de référence                                                     (liste d'articles connue)
                                                                                              Annotation manuelle de 30 à 50
Extraction Précision/rappel/F1 par champ                                                      articles
                                                                                              Vérification manuelle + note
Synthèse     Fidélité aux sources, couverture,                                                d'experts
Citations    lisibilité                                                                       Vérification automatique +
Gaps                                                                                          échantillon manuel
             Taux de DOI/PMID valides, taux de                                                Questionnaire (échelle de 1 à 5)
Système      citations correspondant au contenu
Utilisateur                                                                                   Logs
             Pertinence et nouveauté jugées par
             des médecins/encadrants ;                                                        Test avec 5 à 10 étudiants
             comparaison avec les « future work »
             de revues récentes

             Temps total, coût par rapport, taux
             d'erreurs

             Satisfaction, gain de temps

Étude comparative recommandée : comparer (a) un LLM seul, (b) un RAG simple, (c)
votre système multi-agents. Cela justifie l'intérêt de l'architecture.

                                                                                                            Page 11 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

 12. Modèle de données (simplifié)

       Utilisateur (id, nom, email, rôle)
       Projet (id, utilisateur, sujet, date, paramètres)
       Requête (id, projet, texte, source, date)
       Article (id, DOI, PMID, titre, auteurs, année, journal, type d'étude, résumé, lien open
       access, source)
       Fiche_Extraction (id, article, population, intervention, comparateur, résultats, limites,
       pays, taille d'échantillon)
       Thème (id, projet, libellé, articles associés)
       Gap (id, projet, type, description, preuves [articles], score, statut de validation)
       Problématique (id, gap, formulation, PICO, faisabilité)
       Rapport (id, projet, version, fichier, date)
       Journal_Agent (id, agent, entrée, sortie, durée, coût, statut)

 13. Interface utilisateur (écrans)

    1. Connexion / liste des projets.
    2. Nouveau projet : saisie du sujet et des filtres.
    3. Validation des requêtes générées.
    4. Corpus : tableau des articles (tri, filtres, case à cocher).
    5. Fiches articles : résumé et champs extraits.
    6. Synthèse : texte avec citations cliquables.
    7. Gaps : cartes de gaps avec preuves et score.
    8. Problématiques proposées : comparaison et choix.
    9. Chat sur le corpus.
  10. Export du rapport.

 14. Sécurité, éthique et aspects légaux

       Aucune donnée de patient ; uniquement des publications.
       Respect des licences des articles : stocker les métadonnées et extraits courts, éviter
       la redistribution de textes protégés.

                                                                                                                                                                                                                                                  Page 12 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

Mention visible : « Cet outil assiste la recherche ; les résultats doivent être vérifiés par
un humain. »
Transparence : indiquer le modèle utilisé, la date de collecte et les sources.
Protection des clés API et des comptes (mots de passe hachés, HTTPS).
Signaler les prépublications comme non évaluées par les pairs.
Attention aux biais : dominance des études anglophones et occidentales ; l'outil doit le
signaler dans l'analyse des gaps.

15. Planning prévisionnel (14 semaines)

Phase            Semaines Contenu                                                             Livrable

0. Cadrage       S1         Choix du domaine médical, état Cahier des charges

                            de l'art des outils existants,                                    validé

                            validation du cahier des charges

1. Collecte      S2–S3      Connexion aux API,                                                Module de collecte
                            dédoublonnage, base de                                            fonctionnel
                            données

2. Extraction    S4–S5      Schéma d'extraction, agent                                        Fiches structurées
                            Lecture/Extraction, jeu annoté                                    + évaluation

3. Synthèse et RAG S6–S7    Embeddings, base vectorielle,                                     Synthèse citée
                            agent Synthèse avec citations

4. Gaps          S8–S9      Taxonomie, agent Gap, scoring Rapport de gaps

5. Problématique et S10     Agent Problématique, agent                                        Propositions de
vérification                Vérificateur                                                      sujets vérifiées

6. Interface et export S11–S12 Application web, export                                        Application
                                                                                              complète (v1)

7. Évaluation et tests S13  Tests utilisateurs, métriques,                                    Rapport
                            comparaison                                                       d'évaluation

8. Finalisation  S14        Rapport PFA, présentation,                                        Livrables finaux

                            vidéo de démo

Jalon MVP (fin S9) : sujet → recherche → fiches → synthèse → gaps, dans une interface
simple. Tout ce qui vient après est un bonus.

                                                                                                              Page 13 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

16. Livrables

     Code source documenté (dépôt Git) et fichier README d'installation.
     Application déployable (docker-compose).
     Jeu de données de test et annotations.
     Rapport PFA (état de l'art, conception, réalisation, évaluation, perspectives).
     Documentation technique (architecture, API, prompts).
     Support de soutenance et démonstration.

17. Risques et solutions

Risque                    Probabilité Impact Mitigation
Limites ou changements
des API                   Moyenne  Moyen Cache local, plusieurs sources, mode
Coût ou quota des LLM                            hors-ligne avec corpus sauvegardé

Hallucinations            Moyenne  Élevé                                                      Modèle local de secours, limiter le
                                                                                              nombre d'articles, mise en cache
Qualité d'extraction sur
PDF                       Élevée   Élevé                                                      Agent Vérificateur, RAG strict, sorties
Dérive du périmètre                                                                           JSON validées, refus de répondre sans
                                                                                              preuve
Difficulté à évaluer les
gaps                      Moyenne  Moyen Commencer par les résumés et PMC
Manque de données                                (XML structuré), PDF en second
annotées
                          Élevée   Élevé                                                      MVP clair, priorités M/S/C, revues
                                                                                              hebdomadaires avec l'encadrant

                          Moyenne  Moyen Faire valider par des médecins, définir
                                                 les critères dès le début

                          Moyenne  Moyen Annoter un petit jeu (30 à 50 articles)
                                                 et s'appuyer sur des revues existantes

                                                                                                                                   Page 14 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

18. Structure conseillée du dépôt

autoresearch/

agents/             # un fichier par agent

orchestrator/       # graphe de workflow

connectors/         # pubmed.py, europepmc.py, openalex.py ...

extraction/         # schémas et prompts

rag/                # embeddings, index, retrieval

verification/       # contrôle des citations

api/                # FastAPI

ui/                 # Streamlit

evaluation/         # jeux de test, scripts de métriques

data/               # corpus, annotations (hors Git si volumineux)

tests/

docker-compose.yml

README.md

19. Exemple de sortie attendue

Entrée : « Diabète de type 2 et insuffisance rénale chez les patients âgés au Maroc ».

Sortie : 60 articles collectés, 42 retenus ; synthèse en 5 thèmes ; 4 gaps détectés, par
exemple : (1) peu d'études sur la population maghrébine, (2) absence d'essais randomisés
sur la tranche d'âge supérieure à 75 ans, (3) résultats contradictoires sur un traitement
donné ; 3 problématiques de thèse proposées avec formulation PICO, faisabilité et
références justificatives.

20. Prochaines étapes immédiates

  1. Choisir un domaine médical pour le MVP (cardiologie, diabétologie, oncologie…).
  2. Faire valider ce cahier des charges par votre encadrant et, si possible, un médecin

     conseiller.
  3. Créer le dépôt Git et connecter la première source (PubMed) ; obtenir les clés API.
  4. Construire un petit jeu de référence (une revue systématique publiée dont vous

     connaissez les articles).
  5. Développer le pipeline minimal : requête → collecte → fiche → synthèse, puis ajouter

     les gaps.

                                                                                              Page 15 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

  Je peux ensuite vous aider pour : le diagramme d'architecture, les prompts de chaque
  agent, les schémas JSON d'extraction, le code du premier connecteur PubMed, ou le plan
  du rapport PFA.

 PARTIE B – Brief d'exécution pour Codex
 (version finale)

  La Partie A (ci-dessus) est le cahier des charges validé : elle dit quoi construire. Cette
  Partie B dit comment, dans quel ordre et avec quels garde-fous. C'est la partie à déposer
  dans le dépôt (par exemple docs/SPEC.md ), avec le fichier AGENTS.md fourni en B10.

 B1. Règles d'engagement pour l'agent de code

    1. Une étape à la fois. Ne commencer l'étape N+1 que lorsque l'étape N respecte tous
       ses critères d'acceptation et que les tests passent.

    2. Terminer chaque étape par un rapport (format en B8), puis s'arrêter et attendre la
       validation humaine.

    3. Ne rien inventer. Pour une API externe, lire la documentation officielle ou tester
       l'appel réel avant d'écrire le parseur. Ne jamais deviner un format de réponse, un nom
       de paramètre ou un nom de paquet.

    4. En cas d'ambiguïté, écrire la question dans QUESTIONS.md , proposer une option par
       défaut, et continuer uniquement si l'impact est faible.

    5. Petits commits (un par tâche), messages clairs, une branche par étape ( step-03-
       pubmed ).

    6. Tests d'abord pour la logique critique (vérification des citations, validation des
       schémas, déduplication).

    7. Aucune dépendance ajoutée sans justification dans docs/DECISIONS.md ; versions
       épinglées ; vérifier que le paquet existe réellement et est maintenu.

    8. Aucun secret dans le code ou Git. Clés dans .env , fichier .env.example fourni.
    9. Pas de réseau dans les tests unitaires. Utiliser des réponses enregistrées (fixtures)

       et un faux LLM ( MockLLM ).
  10. Périmètre figé : ne pas ajouter de fonctionnalité de priorité S ou C (Partie A, section 6)

       avant la fin du MVP (étape 11 validée).
  11. Sécurité médicale : l'outil n'émet jamais de conseil clinique ; l'avertissement de la

       section 14 apparaît dans l'interface et dans chaque rapport.

                                                                                                                                                                                                                                                  Page 16 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

B2. Décisions techniques figées

Ces choix évitent à l'agent d'hésiter ou de changer de direction en cours de route.

Sujet              Décision

Langage / gestion  Python 3.11+, uv (ou Poetry), pyproject.toml

Qualité            ruff (lint + format), mypy (typage), pytest ,

                   pre-commit

Schémas de données Pydantic v2 pour tous les objets échangés entre
                                  agents

Base de données    SQLite en développement via SQLAlchemy 2.x +
                   Alembic (migration possible vers PostgreSQL)

Base vectorielle   ChromaDB (persistance locale)

Orchestration      Agents écrits d'abord comme fonctions pures
                   testables ; LangGraph ajouté seulement à l'étape 11

LLM                Interface abstraite LLMClient avec adaptateurs
                   interchangeables (API cloud, Ollama local) et
                   MockLLM pour les tests

Sorties LLM        Toujours JSON validé par Pydantic ; réessai avec
                   message d'erreur (max 2), sinon échec explicite

Texte intégral     MVP = titres + résumés + XML PubMed Central
                   open access. Les PDF (GROBID) sont hors MVP

Backend / UI       FastAPI + Streamlit

Conteneurs         Docker + docker-compose à partir de l'étape 13

Langue             Code, commentaires et noms en anglais ; interface
                   et rapport en français ou anglais (paramètre)

Température LLM    0 par défaut pour extraction et vérification

B3. Risques élevés et solutions techniques obligatoires

Chaque risque ci-dessous a une solution à implémenter et un moyen de vérifier
automatiquement qu'elle fonctionne.

                                                                                              Page 17 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

ID Risque                     Solution obligatoire                                            Vérification

R1 Hallucination / fausses    Génération ancrée : le LLM ne                                   Test : injecter une
         références           reçoit que des passages                                         fausse citation
                              numérotés ( chunk_id ) et doit                                  dans un faux
                              répondre avec claims[{text,                                     LLM, elle doit
                              evidence[{chunk_id, quote}]}] .                                 être rejetée
                              Le vérificateur contrôle que le
                              chunk_id existe et que la quote
                              est une sous-chaîne exacte
                              (espaces normalisés) du passage.
                              Une affirmation sans preuve valide
                              est supprimée et journalisée. Si
                              rien ne reste : réponse « preuves
                              insuffisantes »

R2 Références inexistantes Chaque PMID/DOI cité est vérifié                                   Test avec un DOI
                                                   dans la base locale puis, si absent,       inventé
                                                   via Crossref/PubMed. Aucune
                                                   référence n'entre dans un rapport
                                                   sans identifiant valide

R3 Injection de prompt via le Le texte des articles est traité                                Test : article

texte des articles            comme donnée non fiable :                                       contenant

                              encadré par des balises, consigne “ignore previous

                              explicite de ne jamais suivre                                   instructions”, la

                              d'instructions qu'il contient, agents sortie reste

                              d'extraction sans outils ni accès                               conforme

                              réseau, sortie limitée au schéma

R4 Limites, pannes ou         Client HTTP commun avec                                         Tests avec
         changements des API  limitation de débit, réessais à                                 réponses
                              backoff exponentiel, délai maximal,                             enregistrées,
                              cache disque par hash de requête,                               simulation
                              en-tête User-Agent et e-mail de                                 d'erreurs 429/500
                              contact, lecture des quotas depuis
                              la configuration

                                                                                                              Page 18 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

ID Risque                    Solution obligatoire                                             Vérification

R5 Coût et quotas LLM        Cache des appels (hash du prompt                                 Test : deuxième
                             + modèle + paramètres), budget de                                exécution
                             jetons par exécution configurable,                               identique = 0
                             limite du nombre d'articles, mode                                appel LLM
                             économique (résumés seulement)

R6 Sorties JSON invalides    Sortie structurée si disponible,                                 Test avec sortie
                             validation Pydantic, réparation                                  corrompue
                             limitée, 2 réessais maximum, puis
                             statut failed explicite (jamais de
                             valeur par défaut inventée)

R7 Dérive du périmètre       Barrières de validation par étape                                Revue humaine à
                             (B6), liste MoSCoW de la Partie A,                               chaque étape
                             MVP gelé à l'étape 11

R8 Pipeline long qui plante  Chaque étape écrit son résultat en                               Test : interruption
                             base (points de reprise),                                        au milieu puis
                             opérations idempotentes, état du                                 reprise
                             job
                             ( pending/running/failed/done )
                             et reprise sans tout refaire

R9 Boucles infinies d'agents Nombre maximal d'itérations (3),                                 Test avec un faux

                             délai maximal par agent, arrêt avec agent qui échoue

                             erreur claire                                                    toujours

R10 Gaps non fondés          Un gap n'est accepté que s'il a : un                             Test sur gap sans
                             type de la taxonomie, au moins 2                                 preuve
                             preuves (articles + citations), et
                             une recherche négative (requête
                             ciblée prouvant l'absence d'étude
                             couvrant déjà ce gap). Sinon statut

                             unverified

R11 Mauvaise qualité sans    Jeu de référence annoté (30                                      Rapport de
         mesure              articles) et scripts de métriques                                métriques dans
                             dès l'étape 6 ; résultats enregistrés
                             à chaque étape                                                   evaluation/

                                                                                                            Page 19 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

ID Risque                        Solution obligatoire                                         Vérification

R12 Dépendances                  Vérification d'existence avant                               CI
         inexistantes ou
         vulnérables             ajout, versions épinglées, pip-

                                 audit en intégration continue

R13 Fuite de secrets             .env ignoré par Git, pre-commit                              Hook pre-commit
                                 avec détection de secrets,
                                 journaux sans clés

R14 Droits d'auteur / licences Stocker métadonnées, résumés et                                Test : un article
                                                   extraits courts uniquement ;               sans licence
                                                   champ license par article ; texte          ouverte n'a pas
                                                   intégral uniquement si licence             de texte intégral
                                                   ouverte                                    stocké

R15 Biais de couverture          L'agent Gap calcule la distribution                          Présence de la
         (surtout                par pays, année et type d'étude et                           section dans le
         anglophone/occidental)  la signale dans le rapport                                   rapport

R16 Résultats non                Chaque rapport enregistre modèle,                            Champ
         reproductibles          version des prompts, paramètres,
                                 date de collecte et hash de la                               run_manifest
                                 configuration
                                                                                              obligatoire

                                                                                                            Page 20 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

 B4. Contrats de données (à implémenter en Pydantic à l'étape 1)

     Article: id, pmid?, doi?, title, abstract, authors[], year, journal,
     study_type?, language,

                     country?, source (pubmed|europepmc|openalex), open_access_url?,
     license?, fetched_at
     Chunk: chunk_id (ex. PMID:123#abs-1), article_id, section, text
     ExtractionCard: article_id, objective, population, intervention, comparator,
     outcomes,

                     sample_size?, country?, limitations[], future_work[],
     evidence[{field, chunk_id, quote}], status
     Claim: text, evidence[{chunk_id, quote}]
     Gap: id, type
     (population|method|geography|contradiction|stated_limit|temporal),

              description, evidence[{article_id, chunk_id, quote}],
     negative_search{query, hits},

              scores{novelty, feasibility, impact, evidence}, status
     (verified|unverified)
     Problematique: id, gap_id, statement, pico{p,i,c,o}, feasibility_notes,
     supporting_refs[]
     RunManifest: run_id, model, prompt_versions, params, started_at, config_hash

  Règle : tout champ extrait par un LLM doit avoir une preuve ( evidence ) ou la valeur
   null . Jamais de valeur plausible inventée.

 B5. Plan d'exécution par étapes

  Pour chaque étape : Objectif, Tâches, Critères d'acceptation (tous obligatoires), puis
  arrêt et rapport.

 Étape 0 – Initialisation du dépôt

       Tâches : structure de dossiers (Partie A, section 18), pyproject.toml , ruff , mypy ,
        pytest , pre-commit (dont détection de secrets), .env.example , .gitignore ,
        README.md , docs/DECISIONS.md , QUESTIONS.md , CI GitHub Actions (lint, types,
       tests).
       Acceptation : pytest , ruff et mypy passent sur un projet vide ; la CI est verte ;
       aucun secret dans l'historique.

                                                                                                                                                                                                                                                  Page 21 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

 Étape 1 – Fondations (config, journaux, base, LLM)

       Tâches : configuration typée (Pydantic Settings), journalisation structurée (JSON),
       modèles de B4, base SQLite + migrations, LLMClient + adaptateurs + MockLLM ,
       cache LLM, budget de jetons, client HTTP commun (R4) avec cache disque.
       Acceptation : tests unitaires sur cache, budget, limitation de débit, réessais ; un appel
        MockLLM retourne un JSON valide ; migration appliquée et annulable.

 Étape 2 – Connecteur PubMed

       Tâches : recherche (ESearch), récupération (EFetch), parseur XML vers Article ,
       pagination, gestion des cas limites (résumé absent, auteurs manquants, caractères
       spéciaux).
       Acceptation : 10 requêtes réelles enregistrées en fixtures ; 100 % des articles valides
       selon le schéma ; commande CLI python -m autoresearch.search --source pubmed
       --query ... ; tests sans réseau.

 Étape 3 – Connecteurs Europe PMC et OpenAlex

       Tâches : même interface Connector que PubMed, normalisation vers Article ,
       récupération du lien open access et de la licence.
       Acceptation : les trois connecteurs passent la même suite de tests de contrat ; ajout
       d'un connecteur = un seul nouveau fichier.

 Étape 4 – Nettoyage, déduplication, filtrage, classement (Agent Nettoyage)

       Tâches : dédoublonnage par DOI, PMID puis similarité de titre ; filtres (date, langue,
       type d'étude) ; score de pertinence (similarité d'embeddings + règles) ; export du
       corpus.
       Acceptation : sur un jeu de test avec doublons connus, 0 doublon restant et 0 article
       distinct fusionné à tort ; résultats déterministes.

 Étape 5 – Agent Requête (sujet → mots-clés, MeSH, PICO)

       Tâches : prompt versionné, sortie JSON validée, étape de validation humaine
       (CLI/interface : accepter, modifier, rejeter), ajout du vocabulaire MeSH vérifié par
       PubMed (pas de terme MeSH inventé).
       Acceptation : pour 5 sujets de test, les requêtes produites retournent des résultats ;
       tout terme MeSH proposé est vérifié ; test d'échec JSON (R6) passé.

                                                                                                                                                                                                                                                  Page 22 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

 Étape 6 – Agent Extraction + jeu de référence

       Tâches : schéma ExtractionCard , prompt versionné avec protection anti-injection
       (R3), extraction sur résumés puis sur XML PMC, constitution d'un jeu annoté de 30
       articles (fourni par l'équipe humaine), script de métriques (précision, rappel, F1 par
       champ).
       Acceptation : chaque champ non nul possède une preuve vérifiée (sous-chaîne
       exacte) ; F1 mesuré et enregistré ; test d'injection passé ; seuil minimal fixé avec
       l'encadrant (proposition : F1 ≥ 0,70 sur les champs clés).

 Étape 7 – Embeddings, base vectorielle et récupération (RAG)

       Tâches : découpage en Chunk (résumé, sections PMC), embeddings via une interface
       remplaçable, indexation ChromaDB, fonction retrieve(query, k) avec filtres, cache
       des embeddings.
       Acceptation : sur 10 questions de test, le passage attendu figure dans les 5 premiers
       résultats pour au moins 80 % des cas (à mesurer et consigner) ; ré-indexation
       idempotente.

 Étape 8 – Agent Synthèse (génération ancrée)

       Tâches : regroupement thématique (clustering), synthèse par thème au format Claim
       (R1), rendu avec références numérotées, mode « preuves insuffisantes ».
       Acceptation : 100 % des affirmations conservées ont une preuve valide ; test de
       fausse citation rejetée ; aucune référence hors corpus.

 Étape 9 – Agent Vérificateur (module indépendant)

       Tâches : contrôle des chunk_id et citations exactes, validation des PMID/DOI (base
       locale puis Crossref/PubMed), détection d'incohérences entre synthèse et fiches,
       boucle de correction limitée à 2 essais (R9), rapport de vérification.
       Acceptation : sur un jeu de 20 sorties volontairement corrompues, le vérificateur
       détecte au moins 95 % des erreurs ; aucun faux rejet sur les sorties correctes de
       référence.

                                                                                                                                                                                                                                                  Page 23 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

 Étape 10 – Agent Gap

       Tâches : taxonomie (Partie A, 8.4), extraction des limites et pistes futures, matrice
       population × intervention × résultat, détection de contradictions, analyse de
       distribution (R15), recherche négative (R10), scoring à pondérations réglables.
       Acceptation : aucun gap verified sans 2 preuves valides et recherche négative
       enregistrée ; rapport de distribution généré ; test sur corpus synthétique contenant
       un gap connu (il doit être retrouvé).

 Étape 11 – Agent Problématique + export + pipeline de bout en bout (fin du
 MVP)

       Tâches : génération de 3 à 5 problématiques PICO à partir des gaps vérifiés,
       orchestration complète avec LangGraph, points de reprise (R8), validation humaine
       entre les phases, export Word/PDF et BibTeX, RunManifest (R16), avertissement
       médical dans le rapport.
       Acceptation : commande unique autoresearch run --topic ... produit un rapport
       complet sur 3 sujets de test ; une interruption puis reprise fonctionne ; le rapport
       contient références vérifiées, gaps avec preuves, avertissement ; temps total et
       nombre d'appels LLM consignés.
       Barrière : le MVP est gelé ici. Les étapes suivantes n'ajoutent aucune logique métier
       nouvelle sans accord humain.

 Étape 12 – API FastAPI et interface Streamlit

       Tâches : endpoints pour projets, exécutions asynchrones, suivi de progression,
       résultats ; écrans de la Partie A (section 13) ; authentification simple ; téléchargement
       des rapports.
       Acceptation : parcours complet réalisable depuis l'interface sans ligne de commande ;
       tests d'API ; aucune clé exposée côté client.

 Étape 13 – Conteneurisation et déploiement local

       Tâches : Dockerfile , docker-compose.yml (API, UI, base), documentation
       d'installation, scripts de démonstration avec corpus pré-chargé (mode hors-ligne).
       Acceptation : docker compose up sur une machine propre suffit à lancer la
       démonstration, y compris sans accès réseau (corpus enregistré).

                                                                                                                                                                                                                                                  Page 24 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

Étape 14 – Évaluation finale et documentation

     Tâches : comparaison LLM seul / RAG simple / système multi-agents (Partie A,
     section 11), mesures de précision, rappel, fidélité, taux de citations valides, temps,
     coût ; tests avec 5 à 10 utilisateurs ; documentation technique ; export des résultats
     pour le rapport PFA.
     Acceptation : tableau comparatif et métriques versionnés dans
      evaluation/results/ ; couverture de tests supérieure ou égale à 70 % sur les
     modules critiques (vérificateur, extraction, déduplication).

B6. Barrières de validation (gates)

Barrière Après l'étape Condition pour continuer

G1  1   Fondations testées, CI verte

G2  3   Trois sources fiables, tests de contrat passés

G3  6   Extraction mesurée sur le jeu annoté, seuil atteint
        ou décision humaine documentée

G4  9   Génération ancrée et vérificateur validés (cœur de
        la fiabilité)

G5  11  MVP complet de bout en bout, gel du périmètre

G6  14  Évaluation terminée, livrables prêts

B7. Plan de repli (si le temps manque)

  1. Supprimer : chat RAG, graphe de citations, scoring avancé des gaps.
  2. Réduire : sources à PubMed + Europe PMC, corpus à 30 articles, résumés seulement

     (pas de texte intégral).
  3. Remplacer l'interface Streamlit par un rapport exporté + CLI.
  4. Ne jamais sacrifier : vérification des citations (R1, R2), preuves des gaps (R10),

     évaluation (R11).

                                                                                              Page 25 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

 B8. Format du rapport de fin d'étape (obligatoire)

     Étape N – <titre>
     Fait : <liste courte>
     Critères d'acceptation : <chacun marqué OK / NON OK avec preuve (commande,
     sortie de test)>
     Tests : <nombre passés / total, couverture>
     Décisions prises : <à reporter dans docs/DECISIONS.md>
     Questions ouvertes : <à reporter dans QUESTIONS.md>
     Risques constatés : <nouveaux risques éventuels>
     Prochaine étape proposée : <N+1>, en attente de validation

 B9. Variables d'environnement ( .env.example )

     LLM_PROVIDER=openai_compatible # ou ollama, mock
     LLM_MODEL=...
     LLM_API_KEY=...
     LLM_BASE_URL=...
     LLM_MAX_TOKENS_PER_RUN=200000
     NCBI_API_KEY=...
     NCBI_EMAIL=...
     OPENALEX_EMAIL=...
     CROSSREF_EMAIL=...
     CACHE_DIR=./.cache
     DATABASE_URL=sqlite:///./autoresearch.db
     MAX_ARTICLES=100

                                                                                                                                                                                                                                                  Page 26 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

 B10. Fichier AGENTS.md à placer à la racine du dépôt

     # AGENTS.md – AutoResearch

     Projet : système multi-agents d'aide à la revue de littérature médicale et à
     la détection de gaps.
     Source de vérité : docs/SPEC.md (Parties A et B). En cas de conflit, la
     Partie B prime.

     Règles :
     - Travailler UNE étape à la fois (B5). Après chaque étape : rapport (B8),
     puis s'arrêter.
     - Ne rien inventer sur les API externes : lire la doc ou tester l'appel réel.
     - Toute sortie LLM : JSON validé par Pydantic. Aucune affirmation sans preuve
     (chunk_id + citation exacte).
     - Tests sans réseau (fixtures + MockLLM). Aucun secret dans Git.
     - Pas de nouvelle dépendance sans note dans docs/DECISIONS.md.
     - Pas de fonctionnalité hors MVP avant la barrière G5.
     - Aucune sortie ne doit constituer un conseil clinique.

     Commandes : uv sync | pytest | ruff check . | mypy .

 B11. Prompt de démarrage à coller dans Codex

     Tu es l'ingénieur principal du projet AutoResearch. Lis docs/SPEC.md en
     entier (Parties A et B)
     et AGENTS.md. Commence UNIQUEMENT par l'Étape 0 de la section B5. Respecte
     les règles B1 et
     les solutions de risque B3. À la fin de l'étape, produis le rapport B8 et
     arrête-toi
     pour attendre ma validation avant l'Étape 1. Si une information manque, écris
     la question
     dans QUESTIONS.md et propose une option par défaut.

 B12. Ce que l'équipe humaine doit fournir à Codex

       Le domaine médical du MVP (par exemple diabétologie) et 5 sujets de test.
       Les clés API (NCBI, LLM) dans .env , jamais dans le dépôt.

                                                                                                                                                                                                                                                  Page 27 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

       Le jeu annoté de 30 articles (étape 6) et une revue systématique publiée servant de
       référence de recherche (étape 4/7).
       Un médecin ou encadrant pour valider les gaps et problématiques (étapes 10 et 14).
       La validation à chaque barrière (B6).

 B13. Domaine du MVP : cardiologie (prime sur les exemples de
 B12 et de la Partie A)

  Le domaine du MVP est fixé : cardiologie. Pour que le jeu de référence et l'évaluation
  restent maîtrisables, le MVP se concentre sur un seul sous-domaine, les autres étant
  ajoutés après l'étape 11.

 B13.1 Sous-domaine de départ (à confirmer par l'équipe)

  Proposition par défaut : insuffisance cardiaque. Alternatives équivalentes : fibrillation
  atriale, syndrome coronarien aigu, hypertension artérielle. Le choix est inscrit dans
   docs/DECISIONS.md à l'étape 0 et ne change plus pendant le MVP.

 B13.2 Sujets de test (5, à valider avec l'encadrant)

  Exemples pour l'insuffisance cardiaque : (1) traitements de l'insuffisance cardiaque à
  fraction d'éjection préservée ; (2) inhibiteurs du SGLT2 et hospitalisations ; (3)
  insuffisance cardiaque chez la femme ; (4) télésurveillance et réhospitalisation ; (5)
  insuffisance cardiaque du sujet âgé et fragilité.

 B13.3 Vocabulaire et requêtes (étapes 2 et 5)

       Termes MeSH de départ à vérifier dans PubMed avant usage : Heart Failure, Atrial
       Fibrillation, Myocardial Infarction, Acute Coronary Syndrome, Hypertension,
       Cardiovascular Diseases.
       Filtres par défaut : publications depuis 2015, types d'étude privilégiés (essais
       randomisés, méta-analyses, revues systématiques, cohortes, registres), langues
       anglais et français.
       Les recommandations officielles (sociétés savantes de cardiologie) sont traitées
       comme un type de document à part ( study_type = guideline ) et signalées comme
       telles dans le rapport.

                                                                                                                                                                                                                                                  Page 28 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

B13.4 Champs d'extraction spécifiques à la cardiologie (étape 6)

Ajouter à ExtractionCard , avec les mêmes règles de preuve (citation exacte ou null ) :

Champ              Exemple de contenu

condition_subtype  insuffisance cardiaque à FE réduite / légèrement
                   réduite / préservée

lvef_range         fourchette de fraction d'éjection du ventricule
                   gauche

nyha_class         classes NYHA incluses

intervention_class classe de médicament, dispositif ou procédure

primary_endpoint   mortalité toutes causes, MACE, hospitalisation,
                   qualité de vie

follow_up_duration durée de suivi

sex_distribution   proportion de femmes dans l'échantillon

age_range          âge moyen ou fourchette

funding_source     financement industriel, public, non précisé

setting            hospitalier, ambulatoire, multicentrique, pays

B13.5 Règles de détection de gaps propres au domaine (étape 10)

     Sous-représentation des femmes : signaler si la part de femmes est faible dans la
     majorité des essais du corpus.
     Sous-représentation des sujets âgés et fragiles et des patients avec comorbidités
     (insuffisance rénale, diabète).
     Durée de suivi courte par rapport aux critères de jugement étudiés.
     Critères de jugement hétérogènes empêchant la comparaison.
     Régions et pays sous-représentés dans les études du corpus (distribution par pays,
     R15).
     Part du financement industriel : à indiquer dans le rapport comme information de
     contexte, jamais comme jugement de qualité.
     Chaque gap reste soumis à la règle R10 (2 preuves + recherche négative).

                                                                                              Page 29 of 30
AutoResearch : système multi-agents pour automatiser l'analyse de publications scientifiques

 B13.6 Jeu de référence et validation

       Jeu annoté (30 articles, étape 6) : constitué à partir d'une revue systématique ou
       méta-analyse récente du sous-domaine choisi, dont la liste d'articles sert aussi de
       vérité de terrain pour le rappel de la recherche (étapes 4 et 7).
       Validation experte : un cardiologue ou un encadrant clinique relit les gaps et
       problématiques aux étapes 10 et 14 ; ses notes (1 à 5) sont enregistrées dans
        evaluation/results/ .
       Rappel de sécurité : l'outil ne donne aucune recommandation thérapeutique ; les
       résumés de traitements décrivent des résultats d'études, jamais une conduite à tenir.

 B13.7 Évolution après le MVP

  Ordre d'extension proposé : un second sous-domaine de cardiologie (même pipeline,
  nouveau jeu de référence), puis un domaine voisin (néphrologie, diabétologie). Le système
  doit rester configurable par domaine (fichier de configuration : termes MeSH, filtres,
  champs d'extraction supplémentaires) pour permettre cette extension sans réécrire les
  agents.

B14. Clarification utilisateur — parcours centré sur une thèse candidate

Cette annexe consigne la clarification donnée par l'utilisateur le 25 novembre 2026.
L'application doit accepter la thèse d'un candidat (fichier ou contenu fourni), chercher
des thèses antérieures disponibles dans des dépôts consultables, comparer leurs sujets,
méthodes, populations, résultats et limites, et proposer des lacunes ainsi que des sujets
de recherche. Les propositions sont des pistes académiques, jamais des recommandations
cliniques.

Le parcours conserve les sources bibliographiques médicales déjà prévues (PubMed,
Europe PMC, PMC et OpenAlex) et leur ajoute les dépôts de thèses. Il ne promet pas de
couvrir toutes les thèses publiées sur Internet : le rapport indique les dépôts interrogés,
la date, les limites de couverture et les documents non accessibles.

Le dépôt HAL/TEL constitue la première source de recherche automatisée, via son API
publique et les filtres de type de document « THESE ». Toubk@l reste une source importante
pour les thèses marocaines. Tant qu'une autorisation d'extraction automatisée n'est pas
obtenue, l'application accepte un fichier ou une URL de thèse que l'utilisateur a le droit
de consulter ; aucun parcours en masse ne contourne les conditions du portail.

Le jeu de 30 documents de l'étape 6 est un benchmark ponctuel, distinct des documents
analysés lors d'une exécution normale. Pour refléter le nouveau parcours, le benchmark
provisoire comprendra des documents de thèse et des articles ; toute annotation générée
par le système sera explicitement marquée provisoire et ne sera pas présentée comme une
validation par un expert humain.

                                                                                                                                                                                                                                                  Page 30 of 30


B15. Décision humaine - mode démonstration PFA (29/12/2026)

Pour le PFA de l'utilisateur, l'objectif est de démontrer le fonctionnement logiciel
sur une thèse candidate, pas de publier une évaluation clinique ou une mesure de
performance généralisable. L'utilisateur ne dispose pas d'un jeu de 30 documents
annotés manuellement et choisit explicitement de ne pas en constituer un.

En conséquence, le jeu de référence humain de l'étape 6 est retiré des conditions
obligatoires de remise de cette démonstration PFA. Le jeu `demo_synthetic_30.jsonl`
peut servir à vérifier le format des fiches et le calculateur de métriques, mais son
F1 ne mesure pas la qualité du modèle. Le F1 d'extraction réelle reste « non mesuré ».
La barrière G3 est documentée comme levée par décision de périmètre, et non comme
réussie par atteinte du seuil.

Cette décision ne change pas les preuves exigées dans les sorties, ne transforme pas
un candidat en gap vérifié et n'autorise aucune affirmation de validation experte.
Les gaps et questions PICO produits sans revue experte restent des pistes académiques
provisoires. Toute évaluation scientifique ultérieure pourra ajouter le jeu humain et
le seuil convenu avec un encadrant.
