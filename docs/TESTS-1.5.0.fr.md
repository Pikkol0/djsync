# Scénarios de test — DJSync 1.5.0

Numérotation : thème en 3 lettres + n° (voir `revues/numerotation-tests.md`) ; dans le suivi : « 150 · ACC-1 ».
Règle : un test OK sous Windows est validé ; Mac et Linux seulement pour un point qui leur est propre.

La 1.5.0 se fait en deux étapes : **étape 1, disposition** dans le style actuel (rc.1), publiée et testée seule ;
**étape 2, style** (C267 reCOREdbox / Vibe, C268, C269, C272), ensuite.

## rc.1 (étape 1, disposition)

Fiches codées : C275, C276, C278, C279, C282.
Tests automatiques : `tests/test_v150_disposition.py` (et les tests de l'Accueil mis à jour : `test_v142`,
`test_v143_rc2`, `test_v143_rc2_fiches`, `test_v144_rc1_ui`).

### Accueil allégé, Mode live (C275)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| ACC-1 | Auteur | Windows | Ouvrir l'Accueil avec une clé branchée. | Plus de section « Que voulez-vous faire ? » ; restent la recherche, les cartes des bibliothèques, la grande carte **Mode live**, puis « À régler ». |
| ACC-2 | Auteur | Windows | Regarder la carte de la clé connectée. | Plus de bouton « Diagnostic » ; restent « Ouvrir la bibliothèque », « Analyser » (s'il y a des sons non analysés), « Prêt pour le set ? », « Mettre à jour export.pdb » (si besoin). |
| ACC-3 | Auteur | Windows | Cliquer la carte **Mode live** de l'Accueil. | Le mode live s'ouvre. La carte est à la couleur d'accent (bord et fond teinté), jamais en rouge ; elle saute aux yeux sous les cartes des bibliothèques. |
| ACC-4 | Auteur | Windows | Page Rechercher. | À droite de la recherche, le bouton **Mode live** est mis en évidence (accent, pas rouge) ; un clic ouvre le mode live. |
| ACC-5 | Auteur | Windows | Chaque ancienne tuile retirée a toujours sa place : Télécharger (recherche de l'Accueil, page Rechercher), Analyser (bouton de la carte), Préparer une clé (« Prêt pour le set ? », « Préparer cette clé » d'une clé vierge), Uniformiser (« À régler »), Transférer (Bibliothèque ▸ « Transférer / synchroniser », menu de la carte « Bibliothèque active »). | Toutes accessibles en un ou deux clics. |
| ACC-6 | Auteur | Windows | Changer la couleur d'accent (Paramètres), revenir à l'Accueil et dans Rechercher. | Carte et bouton Mode live suivent la nouvelle couleur. |

### Changer de bibliothèque active en un clic (C276)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| NAV-1 | Auteur | Windows | Clé branchée et Rekordbox installé sur l'ordinateur ; la clé est active. Regarder le bas du volet. | Sous la carte « Bibliothèque active », une ligne « Passer à Cet ordinateur ». La bibliothèque active n'y est jamais. |
| NAV-2 | Auteur | Windows | Depuis la Bibliothèque (ou n'importe quelle page), cliquer « Passer à Cet ordinateur ». | La bibliothèque de l'ordinateur devient active en un clic, sans passer par l'Accueil ; la ligne devient « Passer à <nom de la clé> ». |
| NAV-3 | Auteur | Windows | Deux clés branchées + l'ordinateur. | Une ligne par autre bibliothèque (toujours un clic). Un nom long est coupé par « … », nom entier dans la bulle. |
| NAV-4 | Auteur | Windows | Replier le volet (flèche en bas), puis le déplier. | Replié : pas de lignes (l'anneau de la carte reste) ; déplié : les lignes reviennent. |
| NAV-5 | Auteur | Windows | Débrancher la seule autre clé (ordinateur sans Rekordbox). | La ligne disparaît. |

### Panneau des playlists réglable et repliable (C278)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| BIB-1 | Auteur | Windows | Bibliothèque : tirer le séparateur entre les playlists et la table ; fermer et relancer DJSync. | La largeur choisie est gardée. |
| BIB-2 | Auteur | Windows | Cliquer ‹ en haut du panneau des playlists ; relancer DJSync ; cliquer › à gauche du titre. | Replié : la table prend toute la largeur, › à gauche du titre ; l'état est gardé au relancement ; › rouvre le panneau à sa largeur. |
| BIB-3 | Auteur | Windows | Panneau replié : ouvrir une playlist depuis l'Accueil (lien d'un message) ou Infos ▸ playlist. | La playlist s'ouvre ; rien n'est bloqué par le panneau replié. |

### Actions sur les sons avec une sélection (C279)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| BIB-4 | Auteur | Windows | Bibliothèque, aucun son sélectionné. | Ni « Ajouter à… », ni « Déplacer vers… », ni « Retirer », ni ↑ ↓, ni la corbeille. Restent : filtre, Importer, Suggestions, Colonnes, vue, Transférer / synchroniser, ☰. |
| BIB-5 | Auteur | Windows | Sélectionner 3 sons dans « Tous les titres », puis dans une playlist. | Apparaissent « 3 sons sélectionnés », « Ajouter à… » et la corbeille ; dans une playlist aussi « Déplacer vers… », « Retirer », ↑ ↓. |
| BIB-6 | Auteur | Windows | Cliquer « 3 sons sélectionnés ». | La sélection est retirée, les actions disparaissent. |
| BIB-7 | Auteur | Windows | Fenêtre étroite (860 px), sélection faite. | Aucun bouton coupé ni chevauché (les boutons secondaires passent en icône, puis dans ☰, comme avant). |
| BIB-8 | Auteur | Windows | Touche Suppr avec une sélection, clic droit sur un son. | Inchangés (Suppr demande confirmation, menu complet). |

### Lecteur : clic sur le titre (C282)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| LEC-1 | Auteur | Windows | Lire un son d'une playlist, aller sur l'Accueil, cliquer le titre dans le lecteur. | La Bibliothèque s'ouvre sur la playlist ouverte si le son y est (sinon « Tous les titres »), ligne sélectionnée et visible. |
| LEC-2 | Auteur | Windows | Survoler le titre du lecteur. | Main et bulle « Afficher dans la bibliothèque » pour un son de la bibliothèque ; rien pour un extrait de recherche. |
| LEC-3 | Auteur | Windows | Lire un extrait depuis Rechercher, cliquer le titre. | Rien ne se passe. |
