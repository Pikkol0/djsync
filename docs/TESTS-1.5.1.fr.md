# Scénarios de test — DJSync 1.5.1

Numérotation : thème en 3 lettres + n° (voir `revues/numerotation-tests.md`) ; dans le suivi : « 151 · STY-40 ».
Règle : un test OK sous Windows est validé ; Mac et Linux seulement pour un point qui leur est propre.

Fiches codées : B162, B164, B165, B166, B167, B168, B169, B170, B172, B173, B175, B176, B177, B178, C354, C355, C357, C359, et le site (téléphone,
puis page d'accueil simplifiée). Tests automatiques : `tests/test_v151.py`, `tests/test_v151_cle.py`, `tests/test_v151_liens.py`, `tests/test_v151_rc2.py`. La suite complète tourne aussi avec Qt 6.7.3, celui de la version Mac Intel
(`ci/full/*`, lots « tests Qt 6.7 ») et, à la demande, sur Mac puce Apple et Mac Intel (`mac = true`). Pour chaque build Mac, `packaging/check_macos_min.py` vérifie que tous les
fichiers de l'app acceptent la version de macOS annoncée.

## rc.2

### Clé reformatée pendant que DJSync est ouvert (B178)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| CLE-16 | Auteur | Windows | Clé de test sans rien à garder, ouverte dans DJSync (Accueil affiché) : la formater depuis l'Explorateur de Windows. Attendre 10 secondes, puis la préparer de nouveau dans DJSync. | Un seul message « Clé … débranchée. » ; ni « disk I/O error », ni proposition de rapport. La clé préparée s'ouvre normalement. |

### Aide Mac (B177)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| INS-7 | Testeur Mac Intel | macOS | macOS 11 ou 12, première ouverture : suivre seulement le fond de la fenêtre du .dmg et le guide d'installation, en copiant DJSync dans un dossier du Mac. | DJSync s'ouvre sans autre aide (clic droit ▸ Ouvrir, ou Préférences Système). |
| INS-8 | Auteur | Windows | Lire la partie macOS du guide d'installation (EN et FR), des notes de la rc.2 et du site. | Mêmes consignes partout : copier d'abord, sur la clé ou sur l'ordinateur ; chemin selon la version de macOS. |

## rc.1

### Liquid : lecteur fluide au défilement (B162)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| STY-40 | Auteur | Windows | Style Liquid, mode léger coupé. Bibliothèque avec une longue liste : défiler à la molette, puis en tirant la barre de défilement, en regardant le fond du lecteur. Refaire dans Rechercher et dans l'Accueil (fenêtre basse). | Ce qu'on devine à travers le lecteur suit la liste sans à-coup, à la même vitesse qu'elle. Le verre a le même aspect qu'avant (flou léger, bord déformé, reflets). |
| STY-41 | Auteur | Windows | Mode léger activé (Paramètres ▸ Général), Liquid, défiler dans la Bibliothèque. | Le fond du lecteur reste figé pendant le défilement, comme avant. |

### Préparer les nouveaux sons (C355)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| PSN-6 | Auteur | Windows | Accueil ▸ « Préparer les nouveaux sons », Commencer. Décocher « Lancer la lecture au son suivant » (sous le compteur), puis Entrée, puis Passer. | Le son suivant s'ouvre sans jouer, curseur sur le passage fort ; Espace le lance de là. La case reste décochée d'un son à l'autre et au lancement suivant. |
| PSN-7 | Auteur | Windows | Paramètres ▸ Téléchargement et analyse ▸ Grille et repères : « Préparer les nouveaux sons : lancer la lecture au son suivant ». Le remettre, puis rouvrir le mode. | Même réglage aux deux endroits ; activé par défaut ; activé, chaque son joue dès qu'il s'ouvre, comme en 1.5.0. |

### Clé éjectée ou en lecture seule (B167, B168)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| CLE-14 | Auteur | Windows | Clé ouverte : Accueil ▸ « Éjecter », et regarder aussitôt la carte de la clé et le volet. | Pendant l'éjection, la carte montre « Éjection… » (bouton grisé) au lieu d'« Ouvrir », et le volet ne propose plus d'y passer. À la fin, message « vous pouvez la débrancher », la carte disparaît. Aucune erreur « Database not found ». |
| CLE-15 | Auteur | Windows | Carte SD avec son verrou mis (ou clé en lecture seule) : l'ouvrir, puis créer une playlist. | Message « Cette clé est en lecture seule : vérifiez le verrou de la carte SD, puis rebranchez-la. » ; ni « Errno 30 », ni proposition de rapport. |

### Noms accentués et identité des sons dans export.pdb (B172, B173)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| PDB-5 | Auteur | Windows | Clé remplie par une version précédente, avec des artistes, albums ou titres accentués : l'ouvrir dans DJSync, attendre 10 s, l'éjecter depuis DJSync, puis l'ouvrir dans Rekordbox 7.3 (Device Library et OneLibrary). | Aucun message « bibliothèque corrompue » ni « analysés par une ancienne version ». Sons, playlists et ordre comme avant, accents justes. Dans `djsync.log` : « export.pdb reconciled: … to realign … wrong library id ». |
| PDB-6 | Auteur | Windows | Rouvrir la même clé dans DJSync. | Rien n'est réécrit : pas de nouvelle ligne « reconciled » dans `djsync.log`. |
| PDB-7 | Testeur platines | Platine | Même clé, sur une platine qui lit export.pdb (CDJ-2000NXS2, XDJ-1000…) : parcourir Artistes et Albums de haut en bas, puis charger un son accentué. | Pas de blocage ; noms accentués affichés ; grille, forme d'onde et cues présents. |

### Noms refusés par Windows, veille (B175, C357)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| FEN-4 | Auteur | Windows | Mettre la veille de l'ordinateur à 1 minute, lancer le téléchargement d'une longue playlist ou une grosse analyse, ne plus toucher à rien pendant 5 minutes. Remettre le réglage ensuite. | L'écran peut s'éteindre, l'ordinateur reste éveillé et la tâche va au bout. Une fois la tâche finie, il se met en veille normalement. |

### Liens Spotify (B176, C359)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| SPO-9 | Auteur | Windows | Copier le lien de partage d'une playlist Spotify privée, le coller dans Rechercher ▸ Lien ou playlist, « Lire le lien ». | Message « Spotify n'a pas donné cette liste : la playlist est privée, vide ou introuvable… », en français ; aucune proposition de rapport d'erreur. |
| RCH-4 | Auteur | Windows | Rechercher ▸ Recherche : coller le lien d'une playlist publique (Ctrl+V, sans Entrée). Revenir sur Recherche. Refaire dans Haute qualité avec Entrée. | « Lien ou playlist » s'ouvre et lit la playlist tout de suite. En revenant, le champ de recherche est vide et le lien n'est pas dans les dernières recherches. |

### Fichiers introuvables (B169)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| DIA-11 | Auteur | Windows | Clé de test : déplacer le fichier d'un son dans un autre dossier de la clé (même nom), puis Diagnostic ▸ Fichiers introuvables ▸ Vérifier maintenant. | « Utiliser le fichier trouvé ici » est proposé et coché ; après validation, le son joue, playlists et analyse gardées. |
| DIA-12 | Auteur | Windows | Clé de test : supprimer le fichier d'un son, et copier à sa place dans un autre dossier un son différent renommé au même nom. Vérifier maintenant. | Ce fichier n'est pas proposé. Aucune erreur « Another track of the library already uses this file », aucun rapport d'erreur. |

### Bibliothèque : sélection gardée (B170)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| BIB-17 | Auteur | Windows | Lancer un téléchargement ; pendant ce temps, dans la Bibliothèque, descendre dans la liste et sélectionner trois sons. Attendre la fin du téléchargement. Refaire dans une playlist. | Les trois sons restent sélectionnés et la liste ne remonte pas en haut. En changeant de playlist, plus rien n'est sélectionné. |

### Site sur téléphone

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| SIT-4 | Auteur | Téléphone | (Remplace SIT-3.) Après la fusion : ouvrir https://pikkol0.github.io/djsync/ sans défiler, puis toucher chacune des quatre questions. | On comprend tout de suite ce qu'est DJSync ; titre, bouton, une vidéo et quatre questions, rien d'autre ; chaque question mène à sa réponse. |
| SIT-5 | Auteur | Téléphone, ordinateur | « Appuyez sur un pad » : toucher les huit pads, mettre le son, puis pause. | La forme d'onde défile au-dessus des pads ; chaque pad montre ses points forts, sans extrait vidéo ; le texte ne change pas pendant la lecture d'un pad choisi. |
| SIT-6 | Auteur | Téléphone, ordinateur | « Voir de près » : ouvrir une capture, pincer pour zoomer, glisser, tourner le téléphone, passer à la suivante ; ouvrir les quatre styles. | Images entières dans la page ; en grand, zoom net et fluide ; les quatre styles dans quatre couleurs. |

### Mac : textes et démarrage (B164, B165)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| STY-42 | Testeur Mac | macOS | (Remplace STY-22.) Lancer DJSync, regarder l'Accueil, la Bibliothèque et les Paramètres ; changer de style (les quatre), puis de zoom, puis revenir. | Dès l'ouverture, tous les textes ont une taille cohérente et lisible, la même qu'après un changement de style ou de zoom ; ni textes minuscules, ni boutons plus gros que le reste. En Liquid, police du système ; en Pro, Helvetica ou Arial. |
| STY-43 | Testeur Mac | macOS | DJSync ouvert, passer le Mac du mode sombre au mode clair (Réglages Système ▸ Apparence), puis revenir. | Les textes de DJSync gardent leur taille. |
| DEM-20 | Testeur Mac | macOS | (Remplace DEM-17.) Lancer DJSync, trois fois. | L'écran de démarrage apparaît bien avant la fenêtre (au moins 2 s) ; sa barre avance par étapes ; il se ferme quand la fenêtre est prête. |

### Mac Intel et version de macOS (C354, B166)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| INS-3 | Testeur Mac Intel | macOS | Mac Intel sous macOS 11 ou plus récent : télécharger `DJSync-macOS-Intel.dmg` dans les fichiers de la rc, glisser DJSync sur la clé, l'ouvrir. | DJSync démarre ; Accueil, Bibliothèque, Paramètres s'affichent dans les quatre styles. |
| INS-4 | Testeur Mac Intel | macOS | Sur ce Mac : chercher et télécharger un son YouTube vers la clé, l'écouter, regarder sa grille. | Téléchargement, conversion, analyse et lecture fonctionnent. |
| INS-5 | Testeur Mac Intel | macOS | Dès qu'une version plus récente existe : Paramètres ▸ DJSync ▸ Mettre à jour. | DJSync prend le fichier Intel et redémarre dans la nouvelle version. |
| INS-6 | Auteur | Windows | Lire la page GitHub (README EN et FR), le guide d'installation et le site. | macOS 14 et plus pour puce Apple, macOS 11 et plus pour Mac Intel, partout. |
