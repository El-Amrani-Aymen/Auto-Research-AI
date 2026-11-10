# Journal des décisions

| ID | Date | Décision | Justification / état |
|---|---|---|---|
| D-001 | 2026-11-10 | Python 3.11+, `uv`, `pyproject.toml`, Ruff, mypy, pytest et pre-commit | Choix figés dans la section B2 du cahier des charges. Dépendances de développement épinglées ; aucun paquet applicatif ajouté à l’étape 0. |
| D-002 | 2026-11-10 | Le dépôt suit l’étape 0 de B5 uniquement | La section B1 impose un rapport et une validation humaine avant l’étape suivante. |
| D-003 | 2026-11-10 | Domaine MVP : cardiologie ; sous-domaine proposé : insuffisance cardiaque | La section B13 fixe la cardiologie et propose l’insuffisance cardiaque, mais précise que le sous-domaine est à confirmer. |
| D-004 | 2026-11-10 | Le cahier des charges est conservé en texte UTF-8 dans `docs/SPEC.md` | La Partie B doit être disponible dans le dépôt comme source de vérité ; l’extraction texte garde le document consultable et versionnable. |
| D-005 | 2026-11-10 | Pré-commit utilise `detect-private-key` et des contrôles de fichiers ; aucun scanner de secrets avec téléchargement de règles n’est ajouté | Répond au contrôle anti-clés privées sans ajouter de dépendance d’analyse externe ou de configuration distante à ce stade. À compléter si l’encadrant exige un scanner plus large. |
