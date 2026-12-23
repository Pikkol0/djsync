# Scénarios de test — DJSync 1.5.1

Numérotation : thème en 3 lettres + n° (voir `revues/numerotation-tests.md`) ; dans le suivi : « 151 · STY-40 ».
Règle : un test OK sous Windows est validé ; Mac et Linux seulement pour un point qui leur est propre.

Fiches codées : B162, B164, B165, B166, B167, B168, C354, C355.
Tests automatiques : `tests/test_v151.py`. La suite complète tourne aussi avec Qt 6.7.3, celui de la version Mac Intel
(`ci/full/*`, lots « tests Qt 6.7 »). Pour chaque build Mac, `packaging/check_macos_min.py` vérifie que tous les
fichiers de l'app acceptent la version de macOS annoncée.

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
