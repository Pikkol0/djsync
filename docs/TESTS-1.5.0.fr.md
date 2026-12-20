# Scénarios de test — DJSync 1.5.0

Numérotation : thème en 3 lettres + n° (voir `revues/numerotation-tests.md`) ; dans le suivi : « 150 · ACC-1 ».
Règle : un test OK sous Windows est validé ; Mac et Linux seulement pour un point qui leur est propre.

La 1.5.0 se fait en deux étapes, publiées ensemble dans la rc.1 (décision de l'auteur, 09/12) : **étape 1,
disposition** (C275, C276, C278, C279, C282) et **étape 2, style** (C267 reCOREdbox / Vibe, C268, C269, C272).
Le site en style reCOREdbox est dans une PR à part, fusionnée seulement à la sortie de la 1.5.0 stable.

## rc.1, étape 1 (disposition)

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

## rc.1, étape 2 (style)

Fiches codées : C267 (app : styles reCOREdbox et Vibe, logo), C268, C269, C272.
Tests automatiques : `tests/test_v150_style.py` (et les tests de l'accueil mis à jour : `test_v132_rc2`, `test_v140_rc4`,
`test_v142_lot3`, `test_v142_opus`, `test_v144_rc1_ui`).

### Deux styles, logo (C267)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| STY-1 | Auteur | Windows | Mettre à jour depuis la 1.4.5 (réglages gardés), ouvrir la Bibliothèque. | Style **reCOREdbox** d'office : gris neutres (fond un peu moins noir qu'avant), coins presque droits, table plus dense, ligne sélectionnée pleine à la couleur d'accent (texte toujours lisible), en-têtes de colonnes et barre du lecteur plus marqués. La couleur, le fond et le zoom choisis sont gardés. |
| STY-2 | Auteur | Windows | Paramètres ▸ Accessibilité ▸ Couleurs ▸ **Style** : cliquer « Vibe », puis « reCOREdbox ». | Toute l'application change aussitôt (style d'avant : fond presque noir, coins arrondis), sans redémarrer ; la tuile du style en cours est cochée ; le choix est gardé au relancement. |
| STY-3 | Auteur | Windows | En reCOREdbox, essayer 4 couleurs (dont une claire : jaune, glace) et les fonds Clair et OLED. | Sélection et boutons lisibles partout ; en Clair, la sélection reste douce (pas pleine) ; les autres teintes de fond (bleu nuit, brun…) gardent leurs couleurs. |
| STY-4 | Auteur | Windows | Regarder le logo (volet, icône de la fenêtre et de la barre des tâches, écran de démarrage, accueil) ; changer de couleur dans les Paramètres. | Logo **fixe** : tuile violette, barres blanches, quelle que soit la couleur choisie (option C, 10/12). Pour choisir une couleur (Paramètres, accueil, thèmes prêts) : de simples carrés de la couleur, plus de logos. Premier lancement : couleur par défaut « Violet » (le violet du logo) ; un réglage « Améthyste » d'avant devient « Violet ». |
| STY-5 | Testeur Mac | macOS | STY-1 et STY-2. | Même rendu ; police du système (Inter si elle est installée). |

### Logo animé, retours visuels brefs (C268, C269)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| ANI-1 | Auteur | Windows | Lancer DJSync depuis les sources ou l'exe, regarder l'écran de démarrage Qt (après l'écran fixe de l'exe). | Une onde traverse les 6 barres du logo de gauche à droite, puis un repos d'environ 1 s ; elle peut sauter pendant le chargement (normal) ; l'écran se ferme comme avant. |
| ANI-2 | Auteur | Windows | Transférer une playlist (Bibliothèque ▸ Transférer / synchroniser) jusqu'à l'écriture. | Pendant l'écriture, le logo animé au-dessus de la barre ; il s'arrête au résumé. |
| ANI-3 | Auteur | Windows | Mode léger « Activé » (Paramètres ▸ Général), relancer, refaire ANI-1, ANI-2 et ANI-4 à ANI-8. | Plus aucune animation : logo fixe, pas de flash, jauge et coche affichées d'un coup. Idem avec Windows ▸ Accessibilité ▸ « Effets d'animation » coupé. |
| ANI-4 | Auteur | Windows | Analyser un son de la Bibliothèque ; corriger le titre d'un son (Infos) ; télécharger un son. | La ligne du son concerné flashe brièvement (≈ 0,4 s) à la couleur d'accent quand la table se met à jour ; rien sur les autres lignes ; jamais au premier chargement ni au changement de bibliothèque. |
| ANI-5 | Auteur | Windows | Poser un hot cue (Grille et cues), revenir à la Bibliothèque. | La ligne du son flashe une fois quand la colonne Cues change. |
| ANI-6 | Auteur | Windows | Lancer 3 téléchargements, regarder le volet (« Téléchargements (n) », carte des tâches). | Chaque fois que le compteur change, son texte passe brièvement à la couleur d'accent, sans défilement ni saut de mise en page. |
| ANI-7 | Auteur | Windows | Ajouter 2 sons à une playlist par « Ajouter à… », puis par glisser-déposer sur une autre ; « Déplacer vers… ». | La playlist visée clignote une fois dans l'arbre. |
| ANI-8 | Auteur | Windows | Télécharger un son sur la clé (ou en supprimer un), regarder la jauge de place en bas du volet ; puis Éjecter la clé (éjection sûre). | La jauge glisse vers sa nouvelle valeur (≈ 0,3 s) ; à l'éjection, la coche du message « prête à être retirée » se dessine une fois. |

### Premier lancement en pleine page (C272)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| PRE-1 | Auteur | Windows | Premier lancement (réglages supprimés, ou Paramètres ▸ Accessibilité ▸ « Revoir l'accueil »). | L'accueil couvre toute la fenêtre (pas une fenêtre à part) : logo, « Étape 1 sur 5 · encore 4 », une pastille par page ; page Langue (anglais / français, la page se retraduit aussitôt). |
| PRE-2 | Auteur | Windows | Suivant ▸ parcours **Rapide** ▸ Style ▸ Couleur ▸ C'est prêt ▸ Commencer. | 5 pages ; chaque choix de style ou de couleur s'applique aussitôt à la page et à toute l'app (aperçu en direct) ; « Commencer » lance la visite guidée si la case est cochée. |
| PRE-3 | Auteur | Windows | Revoir l'accueil, parcours **Personnaliser**. | « Étape 2 sur 12 · encore 10 » ; une page par réglage : style, couleur, fond et luminosité (thèmes prêts), taille, qualité YouTube, forme d'onde, raccourci, infobulles, mode léger, puis C'est prêt. Retour revient à la page d'avant avec les choix gardés. |
| PRE-4 | Auteur | Windows | Sur la page Taille, monter à 130 %, puis « Passer cette page ». | Le zoom revient à 100 % (valeur par défaut) et la page suivante s'affiche. |
| PRE-5 | Auteur | Windows | Sur une page du milieu, « Tout passer ». | Les pages restantes prennent leur valeur par défaut (celles déjà vues gardent les choix), pas de visite guidée, arrivée directe sur l'Accueil. |
| PRE-6 | Auteur | Windows | Fenêtre étroite (860 × 600) et zoom 150 % pendant l'accueil. | Rien de coupé : la colonne défile, le pied (Retour, Passer, Tout passer, Suivant) reste visible. |
| PRE-7 | Auteur | Windows | Mise à jour depuis la 1.4.5. | Pas d'accueil (seulement au tout premier lancement). |

## rc.2 (retours de la rc.1)

Fiches codées : B141, B142, B143, C288 à C300 (quatre styles : C297 reCOREdbox, C298 Core, C299 macOS, C300 Vintage ; Vibe devient Core).
Tests automatiques : `tests/test_v150_rc2.py` (et les tests de l'accueil et du style mis à jour).

### Icônes, ordre du démarrage (B141, B142)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| ICO-1 | Auteur | Windows | Remplacer l'ancien DJSync.exe (1.4.5 ou 1.5.0-rc.1) par la rc.2 au même endroit (bureau, clé), lancer une fois, regarder le fichier sur le bureau, la barre des tâches et le raccourci du menu Démarrer. | Nouveau logo partout (tuile violette, barres blanches), sans redémarrer Windows. Si une icône reste ancienne : la noter avec l'endroit. |
| ICO-2 | Testeur Mac | macOS | Installer la rc.2, regarder le Dock, le Finder et Launchpad. | Nouveau logo. |
| DEM-1 | Auteur | Windows | Premier lancement (réglages supprimés) sur un PC avec Rekordbox, clé débranchée. | Les pages d'accueil d'abord ; la question « Ouvrir la bibliothèque de cet ordinateur ? » seulement après « Commencer » (ou « Tout passer »). |

### Accueil : Apparence et pages regroupées (C288, C290, C291, C292, C293, C294)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| PRE-8 | Auteur | Windows | Revoir l'accueil, parcours **Personnaliser**. | 7 pages : Langue, Parcours, **Apparence**, Taille, Qualité, Forme d'onde, **Presque prêt** (« Étape 2 sur 7 · encore 5 »). Parcours Rapide : Langue, Parcours, Apparence, Presque prêt. |
| PRE-9 | Auteur | Windows | Page Apparence, fenêtre de 1280 × 720 environ. | Rien à faire défiler. Dans l'ordre : 1. Style (trois miniatures des vrais écrans : reCOREdbox, Core, macOS, chacune avec ses couleurs), 2. Thèmes prédéfinis, 3. Personnalisation : couleurs principales avec leur nom, « Toutes les couleurs » dans un tiroir replié, puis Fond et Luminosité (pastille de couleur devant chaque nom) sur une ligne. |
| PRE-10 | Auteur | Windows | Sur Apparence : choisir Core, changer sa couleur ; passer à macOS, puis revenir à Core. | Chaque style propose ses couleurs (reCOREdbox : gris et bleu Rekordbox ; Core : graphite et violet ; macOS : gris et bleu système). En revenant à Core, la couleur choisie pour Core est retrouvée. Taille, qualité, forme d'onde ne bougent jamais. |
| PRE-11 | Auteur | Windows | Sur Apparence : choisir un thème prédéfini, puis retoucher la couleur. | Le thème règle couleur, fond et luminosité d'un coup ; la couleur retouchée ensuite ne change ni le fond ni la luminosité. |
| PRE-12 | Auteur | Windows | Page Taille : cliquer 3 fois « + ». | L'exemple d'interface grossit à chaque clic, sans attente ; l'application suit une fois, ≈ 0,6 s après le dernier clic, sans gel. |
| PRE-13 | Auteur | Windows | Page Qualité. | « Autres qualités » déplié d'office ; le tableau « Ce que vous obtenez vraiment » est sous les choix. |
| PRE-14 | Auteur | Windows | Page Forme d'onde. | Bleu, RVB et 3 bandes, chacun avec un même extrait dessiné dans son type ; un clic coche le type choisi (sans redessiner la page). |
| PRE-15 | Auteur | Windows | Page Presque prêt. | Raccourci, bulles d'aide, mode léger (liste) et visite guidée sur une seule page, puis « Commencer ». |

### Changer l'apparence sans gel (C289, C291)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| APP-1 | Auteur | Windows | Paramètres ▸ Accessibilité ▸ Couleurs : changer 3 fois de couleur, puis de fond, puis de langue (Paramètres ▸ Général). | Chaque changement prend environ un quart de seconde (avant : 2 à 3 s) ; un voile « Application… » avec le logo peut apparaître brièvement. |
| APP-2 | Auteur | Windows | Après un changement de couleur, ouvrir chaque page (Rechercher, Bibliothèque, Téléchargements, Paramètres). | Chaque page s'ouvre dans la nouvelle couleur ; la première ouverture d'une page peut prendre un instant. Lecture, téléchargements et clé continuent. |
| APP-3 | Auteur | Windows | Zoom : Ctrl + molette, puis − / + dans les Paramètres. | La valeur suit tout de suite ; l'interface suit après une courte pause, sans gel. |

### reCOREdbox façon Rekordbox (C295)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| STY-6 | Auteur | Windows | Paramètres ▸ Accessibilité ▸ Couleurs : essayer les trois styles sur Bibliothèque, Rechercher, Paramètres. | **reCOREdbox** (copie de Rekordbox) : gris et bleu Rekordbox, angles droits, texte plus petit (Inter), tables denses à lignes alternées et traits de colonnes, tonalité en texte coloré, volet compact. **Core** (DJSync) : touches en relief, voyant d'accent sur l'entrée active, titres et en-têtes en Archivo (en-têtes en capitales), vu-mètres en segments (jauge de place, progression), faders à curseur rectangulaire, étiquettes carrées. **macOS** : grands arrondis, boutons en verre, sélection en pilule dans le volet, sélection bleue pleine, police du système. Les trois se distinguent au premier coup d'œil. |
| STY-7 | Auteur | Windows | En reCOREdbox, colonnes BPM et Durée d'une longue liste. | Chiffres alignés (chasse fixe). |
| STY-8 | Testeur Mac | macOS | STY-6. | Même rendu, police Inter (fournie avec l'app). |
| STY-9 | Auteur | Windows | Mise à jour depuis la rc.1 (fond par défaut, style Vibe ou reCOREdbox). | reCOREdbox : fond « Gris neutre » (même aspect qu'en rc.1) ; Vibe devient Core avec vos couleurs ; l'ancien fond par défaut s'appelle « Presque noir ». |
| STY-10 | Auteur | Windows 11 | Style macOS. | Barre de titre sombre en matériau Mica, coins de fenêtre arrondis ; en revenant à reCOREdbox, barre de titre normale. |
| STY-11 | Testeur Mac | macOS | Les trois styles. | Même rendu ; en macOS, police du système (SF). |
| STY-13 | Auteur | Windows | Style **Vintage** (C300) sur Accueil, Bibliothèque, Paramètres. | Chaîne hi-fi des années 70 : fond de bois sombre, touches en bakélite à liseré alu, titres et sections ambre, en-têtes de colonnes en alu brossé, cadres en relief, vu-mètres verts à rouges, boutons ronds argentés pour les curseurs. Tout reste lisible. |
| STY-12 | Auteur | Windows | Premier lancement (réglages supprimés). | Style reCOREdbox avec les couleurs de Rekordbox (gris Rekordbox, bleu Rekordbox) ; modifiables ensuite. |

### Accueil de l'app et Bibliothèque (C296, B143)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| ACC-7 | Auteur | Windows | Ouvrir l'Accueil. | Deux grandes tuiles côte à côte, même style : « Transférer et synchroniser » et « Mode live » ; l'une sous l'autre si la fenêtre est étroite. La tuile Transfert ouvre la page de transfert. |
| LEC-4 | Auteur | Windows | Dans une longue liste (« Tous les titres », 500 sons et plus), lire un son du bas, aller sur l'Accueil, cliquer le titre dans le lecteur. | La Bibliothèque s'ouvre, la ligne du son est sélectionnée et amenée au milieu de l'écran, sans avoir à faire défiler. |

## rc.3 (quatre styles d'après le moodboard, retours de la rc.2)

Fiches codées : C297 (reCOREdbox), C299 (**LiquiDJ**, façon iOS / iPadOS en Liquid Glass, remplace macOS ; clé
interne `ios`), C300 (Vintage, années 2000), C301 (Vibe,
le style initial, rétabli tel quel) ; Core (C298) retiré avec la police Archivo et les en-têtes en capitales.
Retours de la rc.2 : B144 (DEM-1), C302 (LEC-4), C303 (PRE-12).
Règle : un style change la matière (couleurs, formes, densité, police), jamais la place ni le fonctionnement d'une
fonction. La couleur reste au choix et retenue par style.
Tests automatiques : `tests/test_v150_rc3.py`, dont `test_same_functions_in_every_style` (mêmes actions et mêmes
emplacements dans les quatre styles), et les tests de la rc.2 et du style mis à jour.

### Quatre styles (C297, C299, C300, C301)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| STY-14 | Auteur | Windows | Style **reCOREdbox**, Bibliothèque : lire un son, en sélectionner un autre. | Look de Rekordbox : fond noir, texte de 11 px (Arial), lignes de 17 px, lignes alternées et traits de colonnes, en-têtes gris, sélection bleue pleine (#1F6FE5) en texte blanc, son chargé en vert sur toute la ligne, dossiers orange, entrée active du volet en bleu plein, petits boutons gris carrés. Disposition de DJSync (volet, arborescence, table, lecteur en bas). |
| STY-15 | Auteur | Windows | Style **Vibe**, comparer avec la 1.4.5 (ou une capture). | Le style d'origine de DJSync, tel quel : fond « Presque noir », violet, coins arrondis, police du système, sélection discrète, pastilles de tonalité rondes. |
| STY-16 | Auteur | Windows | Style **LiquiDJ**, sur Accueil, Bibliothèque, Paramètres. | App d'iPad : entrée active du volet en pilule bleue, grand titre gras, listes et table en encart arrondi (séparateurs en retrait, sans traits verticaux), boutons en capsule de verre, champs arrondis, lecteur en capsule de verre flottant sur les pages. L'arborescence des playlists reste dans sa colonne, les boutons à leur place. |
| STY-17 | Auteur | Windows | Style **Vintage**, sur Accueil, Bibliothèque, Paramètres, en lisant un son. | Logiciel des années 2000, sombre : volet et lecteur en métal brossé, boutons brillants en relief (reflet sur la moitié haute), listes et champs creusés, en-têtes de colonnes brillants, sélection en dégradé, bouton Lecture en bille de verre, titre du son dans un afficheur LCD vert (pochette gardée), jauge de place en segments verts, curseurs ronds argentés. Tout reste lisible. |
| STY-18 | Auteur | Windows | Dans chaque style : volet (chaque entrée), Bibliothèque (filtre, playlist, sélection, Ajouter à…, Colonnes, Essentiel, Transférer, ☰, Supprimer), lecteur (Lecture, Précédent, Suivant, grille, menu du son, volume), Paramètres. | Les mêmes fonctions, au même endroit, et elles marchent dans les quatre styles. |
| STY-19 | Auteur | Windows | Paramètres ▸ Accessibilité ▸ Couleurs : changer la couleur en LiquiDJ, passer à reCOREdbox, revenir à LiquiDJ. | Chaque style propose ses couleurs (reCOREdbox : noir et bleu Rekordbox ; Vibe : presque noir et violet ; LiquiDJ : noir et bleu système ; Vintage : métal brossé et bleu) ; la couleur choisie pour LiquiDJ est retrouvée. Quatre miniatures de style. |
| STY-20 | Auteur | Windows | Mise à jour depuis la rc.2 avec le style Core, puis avec macOS. | Core devient **Vibe**, macOS devient **LiquiDJ**, avec les couleurs que vous y aviez. |
| STY-21 | Auteur | Windows 11 | Style LiquiDJ, puis reCOREdbox. | En LiquiDJ : barre de titre sombre en matériau Mica, coins arrondis ; en reCOREdbox : barre de titre normale. |
| STY-22 | Testeur Mac | macOS | Les quatre styles. | Même rendu ; en LiquiDJ, police du système (SF Pro) ; en reCOREdbox, Helvetica ou Arial. |
| STY-23 | Auteur | Windows 11 | Style LiquiDJ : clic droit sur un son, ouvrir une liste déroulante (Paramètres), survoler un bouton (bulle). | Menus, listes déroulantes et bulles en verre : translucides, fond flouté derrière (Acrylic de Windows 11), coins arrondis. Sous Windows 10 : translucides sans flou. |
| STY-24 | Auteur | Windows | Style LiquiDJ, Bibliothèque « Tous les sons » (longue liste) : faire défiler, puis aller tout en bas ; ouvrir Accueil, Paramètres, Grille et cues. | Le lecteur flotte en capsule de verre au-dessus de la table : les lignes passent dessous, floutées ; tout en bas, la dernière ligne remonte au-dessus de la capsule. Sur les autres pages, rien n'est caché sous la capsule. Défilement horizontal de la table à la molette (Maj) ou au pavé. En mode léger : verre figé (pas de flou en direct). |

### Retours de la rc.2 (B144, C302, C303)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| DEM-2 | Auteur | Windows | Version **portable** (exe sur le bureau ou la clé) : quitter DJSync, supprimer le dossier `.djsync\data` (ou `DJSync_Data`) à côté de l'exe, PC avec Rekordbox, clé débranchée, relancer. Version installée : supprimer `%APPDATA%\DJSync`. | Les pages d'accueil s'affichent ; en version portable seulement, la question « Ouvrir la bibliothèque de cet ordinateur ? » vient après « Commencer » (la version installée l'ouvre d'office). Si l'accueil manque : envoyer le journal (Retours ▸ rapport), il dit où sont lus les réglages. |
| LEC-5 | Auteur | Windows | Lire un son, cliquer sur son titre dans le lecteur ; puis menu du son (⋯) ▸ « Afficher dans la bibliothèque ». | Le clic sur le titre ne fait plus rien ; le menu du son affiche toujours le son dans la Bibliothèque. |
| PRE-16 | Auteur | Windows | Revoir l'accueil, parcours **Personnaliser**. | 6 pages : Langue, Parcours, Apparence, Qualité, Forme d'onde, Presque prêt (« Étape 2 sur 6 · encore 4 ») : plus de page Taille (le zoom reste dans les Paramètres et avec Ctrl + molette). |

## rc.4 (retours de la rc.3, CI, fluidité, démarrage)

Fiches codées : B145, B146, B147, B148, C304, C305, C306, C307, C309, C310, C311.
Noms affichés des styles (C307) : **Classic** (clé `vibe`), **Liquid** (`ios`), **Pro** (`recoredbox`), **Analog**
(`vintage`) ; réglages gardés. Options choisies en session : C310, reconstruction accélérée (couleurs « lues au
dessin » : fiche à part, après la 1.5.0) ; C305, pages qui défilent et cartes (tableaux, en-têtes de colonnes et
volet latéral : fiche à part). C306 : le mode léger d'office sur un PC lent n'est pas fait (proposition à confirmer).
B146 : les tests Windows lisent les polices du système (la plateforme sans écran n'en voyait aucune depuis le
retrait d'Inter) ; Liquid hors Mac et Windows : police proche de SF Pro.
Mesures sur un vrai PC (pas d'accès à la tour pendant la session) : BIB-12 et GEL-5 ci-dessous.
Tests automatiques : `tests/test_v150_rc4.py` (dont les mesures B148 et C310), tests de la rc.2, de la rc.3 et du
style mis à jour (C306 : Liquid par défaut sur une installation neuve ; C307 : nom affiché).

### Fluidité et interface instantanée (B148, C310)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| BIB-12 | Auteur | Windows | Bibliothèque « Tous les sons », fenêtre agrandie, toutes les colonnes : faire défiler vite à la molette puis au pavé, dans les 4 styles ; recommencer avec des sons or / argent (Qualité) visibles. | Défilement fluide, sans saccade (en 1.5.0-rc.3 : 15-25 images/s). Mesure dans le cloud : ≈ 28 → 6 ms par image pour 80 cases. Le reflet or / argent passe toujours. |
| GEL-5 | Auteur | Windows | Bibliothèque ouverte : changer la couleur (Paramètres ▸ Apparence), puis le zoom (Ctrl + molette), puis le fond, en Pro et en Liquid. | Le voile « Application… » ne fait que passer ; changement environ deux fois plus rapide qu'en rc.3 (cloud : ≈ 350 → 150 ms). La page affichée reste la même. |

### Retours de la rc.3 (B145, C307, C309, C306)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| STY-25 | Auteur | Windows | Styles **Pro** et **Analog** : Téléchargements ▸ Analyse (sons à analyser). | Le bouton « Analyser » de chaque ligne tient dans sa ligne, sans déborder sur les voisines (aussi en Classic et Liquid). |
| STY-26 | Auteur | Windows | Paramètres ▸ Apparence, accueil (Apparence), bulle des styles, en anglais puis en français. | Les styles s'appellent **Classic**, **Liquid**, **Pro**, **Analog** ; le style choisi avant la mise à jour est gardé. |
| PRE-17 | Auteur | Windows 11 | Accueil, parcours Personnaliser ▸ Apparence, fenêtre de 690 px de haut, dans les 4 styles. | Sous chaque style, une ligne : Classic « l'apparence d'origine de DJSync, sombre et sobre », Liquid « verre flouté et formes arrondies, le plus moderne », Pro « dense et familier comme Rekordbox, plus de sons à l'écran », Analog « métal brossé, écran LCD et jauges, l'esprit du matériel DJ ». La page tient sans défiler, Liquid compris. |
| PRE-18 | Auteur | Windows | Installation neuve (supprimer `.djsync\data` à côté de l'exe, ou `%APPDATA%\DJSync`), lancer ; puis « Réglages par défaut » sur une installation existante. | Premier lancement en **Liquid** (noir, bleu système) ; « Passer » sur la page Apparence garde Liquid. Une installation qui avait déjà un style le garde. |

### Liquid : listes sous le lecteur, verre (C304, C305)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| STY-27 | Auteur | Windows | Style Liquid : Accueil, Paramètres, Téléchargements, Bibliothèque, Doublons : faire défiler jusqu'en bas. | Les listes passent sous la capsule du lecteur (floutées dessous) ; tout en bas, la fin de la liste remonte au-dessus. Une page dont le bas n'est pas une liste (Recherche : boutons Écouter / Télécharger) garde la place de la capsule. Rien ne change de place. |
| STY-28 | Auteur | Windows | Style Liquid, Accueil (fenêtre basse) : faire défiler ; regarder le volet avec une tâche en cours (Téléchargements, Activité) ; laisser l'app sans bouger une minute (Gestionnaire des tâches). | Titre et recherche restent collés en haut dans une barre en verre, l'Accueil défile dessous, flouté. Cartes du volet en verre. Au repos, presque pas de calcul (le flou n'est refait que quand la page bouge). En mode léger : verre figé. |

### Démarrage et site (C311, B147)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| DEM-15 | Auteur | Windows | Double-clic sur DJSync.exe (déjà installé), dans deux styles et deux couleurs différents (quitter entre les deux). | **Un seul écran**, dès le clic, aux couleurs choisies au lancement d'avant : logo, nom, version, barre qui avance et étape (« Démarrage… », « Chargement des modules… », « Ouverture de la bibliothèque… ») ; il se ferme quand la fenêtre apparaît. Plus d'image violette fixe avant. |
| DEM-16 | Auteur | Windows | Mettre à jour la clé avec un nouvel exe (version différente), puis premier lancement d'un exe sur une clé vide. | Même écran : « Mise à jour de DJSync A → B… » puis « Installation de DJSync … sur cette clé… », barre jusqu'à environ 60 %, puis les étapes de l'app. Si l'app ne démarre pas, l'écran se ferme (au plus 2 min). |
| DEM-17 | Testeur Mac | macOS | Lancer DJSync. | Écran de démarrage avec la même barre et les mêmes étapes, fermé quand la fenêtre est prête. |
| SIT-2 | Auteur | GitHub | Après la fusion de la PR (le site change sur `main`), Actions ▸ Pages. | Deux étapes, « build » puis « deploy » : le site se publie sans « paquet introuvable ». |

## rc.5 (Liquid d'après le moodboard, Paramètres, animations, premier accueil, ajouts)

Fiches codées : B149, B150, B151, C314, C315, C316, C317, C319, C320, C321, C322, C323.
Moodboard validé le 11/12 (canevas « DJSync — moodboard rc.5 ») ; retouches appliquées : Fond avec le même sélecteur
que la couleur d'accent (pastilles, « Tous les fonds », « Autre… »), styles en 2 × 2, fondu de la couleur choisie en
haut de toutes les pages Liquid. Liquid propose maintenant le **violet** (installation neuve et « Réglages par
défaut ») ; un style déjà réglé garde ses couleurs. Le nom de l'application qui a inspiré le style n'apparaît nulle
part dans DJSync. Règle des styles : `test_same_functions_in_every_style` reste vert ; l'en-tête de playlist
(C319) n'existe qu'en Liquid et Classic, comme validé. Paramètres : les listes de 2 à 5 choix courts deviennent des
segments ; une liste aux libellés longs (format des FLAC pour les anciennes platines) reste une liste. Au passage :
le réglage « Luminosité » portait le même nom interne que le mode léger, et changer la luminosité pouvait écrire
une valeur inconnue dans le mode léger ; corrigé.
Tests automatiques : `tests/test_v150_rc5.py` (dont les mesures B148 et C310 en Liquid), tests des rc.2 à rc.4 et du
style mis à jour (Apparence à part, accueil en deux pages Style puis Couleurs, segments, violet).

### Liquid façon moodboard (C314, C320, B149)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| STY-29 | Auteur | Windows | Style Liquid : Accueil, Recherche, Bibliothèque, Téléchargements, Paramètres ; survoler les cartes de l'Accueil. | Fond noir profond, volet noir, couleur choisie en fondu en haut de chaque page, gros titres gras, boutons en pilule (pleins de la couleur ou contour gris), cartes qui s'éclairent au survol, vignettes d'icônes en dégradé (bibliothèques, Transférer, Mode live), puces « À régler ». Rien ne change de place par rapport à Pro. |
| STY-30 | Auteur | Windows | Liquid, Accueil : regarder le haut de page (titre et recherche), puis faire défiler. | Plus de bandeau noir derrière le titre et la recherche : verre léger sur toute la largeur, la couleur passe à travers ; recherche en pilule et bouton rond. |
| STY-31 | Auteur | Windows | Liquid : lire un son avec une pochette colorée, puis un son sans pochette ; recommencer en mode léger. | La capsule du lecteur se teinte légèrement de la couleur de la pochette ; sans pochette, verre d'origine ; en mode léger, jamais teintée. Bouton lecture blanc, icône noire. |

### Animations (C315, B150)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| ANI-9 | Auteur | Windows | Bibliothèque : analyser un son, corriger un titre, puis ouvrir une playlist pendant qu'une analyse se termine. | La ligne changée flashe (comme dans Tâches en cours), y compris quand la liste vient d'être rechargée ; un son téléchargé ou ajouté glisse dans la liste (bande de la couleur qui la parcourt) puis flashe. |
| ANI-10 | Auteur | Windows | Paramètres ▸ Accessibilité ▸ Animations : Toutes, puis Essentielles, puis Aucune ; à chaque fois : survoler une ligne de la Bibliothèque et la carte Mode live, sélectionner un son, rouvrir le volet des playlists (›), ouvrir un menu. | Toutes : bouton lecture rond au survol (ligne et carte ; un clic lance la lecture), actions de la sélection et volet qui glissent, menus qui glissent (fondu en Liquid). Essentielles : seulement les flashs, jauges et coches. Aucune : rien ne bouge. Le choix est gardé au redémarrage. |

### Paramètres et sélecteurs de couleur (C316, C323, B151)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| PAR-1 | Auteur | Windows | Paramètres ▸ Apparence, dans les 4 styles. | Style : 4 miniatures de même taille en 2 × 2, une ligne de description, sélection par contour. Thèmes prêts en grille régulière. Couleur d'accent et Fond : mêmes sélecteurs ; Luminosité en segments. Titre à gauche, aide sous le titre, réglage juste à côté. |
| PAR-2 | Auteur | Windows | Couleur d'accent : « Toutes les couleurs », choisir une couleur du tiroir ; puis « Autre… » et une couleur libre ; même chose pour le Fond (« Tous les fonds », « Autre… »). | Plus de Violet en double ; le tiroir montre toute la liste de la 1.4.5 (Vives, Profondes, Douces, Styles) ; la couleur libre est appliquée et nommée « Autre (#RRGGBB) » ; un fond libre trop clair est assombri pour rester lisible. Choix retenus par style. |
| PAR-3 | Auteur | Windows | Parcourir toutes les sections des Paramètres, fenêtre large puis étroite (860 px). | Une page par section, volet gardé ; listes de 2 à 5 choix en segments, cases en interrupteurs, curseurs inchangés ; en fenêtre étroite, le titre passe au-dessus du réglage, rien ne déborde. Accessibilité : Taille, Aide à l'écran, Animations. |

### Premier accueil (C317)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| PRE-19 | Auteur | Windows | Installation neuve (ou Paramètres ▸ Revoir l'accueil), fenêtre en 1280 × 720 puis agrandie, dans 2 styles. | Page Style : 4 grandes miniatures en 2 × 2 qui se partagent la page ; page Couleurs ensuite (thèmes prêts, couleur, fond, luminosité). Les pages occupent toute la largeur ; aucune ne défile, même en 1280 × 720. |

### Ajouts (C319, C321, C322)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| BIB-13 | Auteur | Windows | Liquid puis Classic : ouvrir une playlist de 4 sons ou plus, une de moins de 4, « Tous les sons » ; cliquer l'image ▸ « Changer l'image… », choisir une photo, redémarrer ; puis « Revenir aux pochettes ». En Pro et Analog : pas d'image. | Mosaïque des 4 premières pochettes ; dégradé de la couleur sinon ; la photo choisie reste après redémarrage, gardée dans les données de DJSync seulement (rien sur la clé ni dans Rekordbox). |
| BIB-14 | Auteur | Windows | Dans les 4 styles : playlist vide ; recherche sans résultat ; débrancher la clé (Bibliothèque) ; Diagnostic ▸ Fichiers introuvables sur une bibliothèque propre. | Un dessin adapté au style (trait fin, verre, carré, LCD), une phrase et le bouton utile : Rechercher ; Haute qualité / Soulseek ; Utiliser Cet ordinateur ; coche « Rien à régler ». |
| STY-32 | Auteur | Windows | Style Analog : lire un son, mettre en pause ; passer en mode léger, puis Animations = Aucune. | Vu-mètre gauche / droite dans le lecteur, vert → jaune → rouge, crête maintenue un instant ; au repos en pause ; figé en mode léger et avec Aucune. |

## rc.6 (retours de la rc.5 : micro-fenêtres, Liquid plus fin, Apparence)

Fiches codées : B152, B153, B154, B155, C324, C325, C326, C327, C328, C329, C330.
Micro-fenêtres (B152) : trouvées en lançant l'app et en notant chaque fenêtre de premier niveau montrée pendant les
changements de style, de couleur et de fond, l'ouverture des pages et l'accueil. Causes : l'aide des lignes de
Paramètres (≈ 32 petites fenêtres à chaque reconstruction), deux boutons de l'accueil et la mosaïque de playlist,
rendus visibles avant d'être placés dans la page. Barre du haut (B153) : le cadre Windows (sombre, Acrylic, coins) et
l'icône étaient refaits à chaque reconstruction ; ils ne le sont plus que s'ils changent (à juger sous Windows 11).
Écrans de chargement vérifiés : le voile « Application… » s'affiche avant chaque reconstruction (et prend maintenant
la nouvelle couleur) ; écrans de démarrage et pages vides : tests verts. L'accueil garde les couleurs repliées (il
doit tenir sans défiler) ; les Paramètres les montrent toutes.
Tests automatiques : `tests/test_v150_rc6.py` (dont un espion qui échoue si une fenêtre éclair s'ouvre), tests des
rc précédentes mis à jour (62 couleurs, familles en rangées, aide en infobulle, styles en ligne).

### Fenêtres éclair et barre du haut (B152, B153)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| FEN-1 | Auteur | Windows | Paramètres ▸ Apparence : changer de style, de couleur d'accent puis de fond ; ouvrir la Bibliothèque, une playlist, l'accueil (Aide ▸ Revoir l'accueil). | Aucune petite fenêtre ne s'ouvre, même un instant. |
| FEN-2 | Auteur | Windows | Changer plusieurs fois de couleur d'accent sans changer de style ni de luminosité, en regardant la barre de titre Windows. | La barre de titre ne tremble plus ; le voile « Application… » montre le logo dans la nouvelle couleur. |

### Liquid (C325, C327)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| STY-33 | Auteur | Windows | Style Liquid, zoom par défaut : Accueil, Bibliothèque, Paramètres. | Texte, titres et icônes plus petits et plus fins qu'en rc.5 (plus de graisses très épaisses) ; lignes de liste un peu moins hautes ; rien ne change de place. |
| STY-34 | Auteur | Windows | Liquid : regarder le lecteur et le haut de page au-dessus d'une liste colorée, faire défiler. | Verre plus transparent, flou doux, sans grain ni damier. |

### Bibliothèque (C324, C326)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| BIB-15 | Auteur | Windows | Survoler les lignes de la Bibliothèque (animations « Toutes »). | Plus de bouton lecture rond sur la ligne ; le double-clic lance toujours la lecture ; la carte Mode live garde le sien. |
| BIB-16 | Auteur | Windows | Liquid ou Classic : ouvrir une playlist dont seuls quelques sons ont une pochette, puis une sans aucune pochette. | Mosaïque de 4 vraies pochettes prises dans la playlist (aucune case grise) ; 1 à 3 pochettes : la première en grand ; aucune : dégradé. |

### Paramètres ▸ Apparence (B154, C328, C329, C330)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| PAR-4 | Auteur | Windows | Parcourir les sections des Paramètres ; survoler le titre d'une ligne. | Plus d'aide sous les titres ni de ⓘ ; l'aide s'affiche en infobulle au survol de la ligne. La recherche des Paramètres trouve toujours un réglage par un mot de son aide. |
| PAR-5 | Auteur | Windows | Apparence : regarder le choix du style. | 4 petites miniatures sur une ligne (nom seul, description en infobulle), bien moins de place qu'en rc.5. |
| PAR-6 | Auteur | Windows | Apparence : couleur d'accent et fond, en Sombre puis en Clair. | Toutes les couleurs affichées d'office par famille (Néon en tête, puis Vives, Profondes, Pastel, Styles) ; tous les fonds affichés d'office, chacun en mini-fenêtre (volet teinté, carte, trait de couleur) bien distincte en sombre comme en clair ; le fond choisi est entouré de la couleur d'accent. |
| PRE-20 | Auteur | Windows | Premier accueil, page Couleurs (1280 × 720). | « Star DJSync on GitHub » entier (page Langue) ; la page Couleurs tient toujours sans défiler (couleurs repliées derrière « Toutes les couleurs »). |

## rc.7 (retours de la rc.6 : préparer les sons, cues directs, Liquid)

Fiches codées : B156, B159, C270, C331, C332, C333 (réunit C274), C335 (réglage), C336, C339, C340. Numéros du suivi : B152 et C324 à C327 créées dans le suivi
le 14 et le 15/12 sont renommées B156, C332 à C335 (numéros déjà pris par la rc.6).
B156 : une sonde note chaque fenêtre créée pendant le démarrage dans les 4 styles. Elle trouve quatre fenêtres créées
puis fermées aussitôt, une par miniature de style (Paramètres construits au lancement), jamais affichées sous Linux :
les miniatures sont maintenant faites sans fenêtre (image identique). Deux autres causes possibles sous Windows
retirées : la commande « ver » que Python peut lancer pour lire la version du système, et deux appels de FFmpeg sans
« pas de console ». Cause non confirmée sur un vrai PC : si une fenêtre revient, mesure dans une prochaine version.
Tests automatiques : `tests/test_v150_rc7.py`.

### Démarrage (B156)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| FEN-3 | Auteur | Windows | Fermer puis relancer DJSync trois fois, en regardant entre l'écran de lancement et la fenêtre. | Aucune petite fenêtre, même un instant. |

### Grille et cues (C336)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| GRI-10 | Auteur | Windows | Grille et cues ▸ Cues, sur un son sans cue : « Proposer des cues », écouter chaque pad, décaler la grille de 10 ms, puis « Retirer les cues proposés ». | Plus de fenêtre : les cues se posent sur les pads libres ; ils suivent la grille ; un clic les retire, les vôtres restent. Rien n'est écrit avant Enregistrer. |
| GRI-11 | Auteur | Windows | Ouvrir un son marqué « 1er temps : à vérifier ». | Un simple rappel, plus de boutons d'écoute temps par temps ; « Temps choisi = 1 » puis Enregistrer, ou « Grille juste », retirent le rappel. |

### Préparer les nouveaux sons (C331, C333)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| PSN-1 | Auteur | Windows | Accueil ▸ « Préparer les nouveaux sons », choisir une playlist, Commencer ; Entrée sur un son juste, corriger le suivant (décaler, ½ temps, × 2) puis Entrée, Passer le troisième. | Chaque son joue depuis un passage fort ; compteur et barre avancent ; Entrée enregistre, marque la grille vérifiée et ouvre le suivant ; à la fin, bilan et retour à la page de départ. |
| PSN-2 | Auteur | Windows | Quitter au milieu (Retour), puis recommencer sur la même playlist. | Les sons vérifiés ne reviennent pas ; les sons passés reviennent. |
| PSN-3 | Auteur | Windows | Cocher « Proposer des cues sur chaque son » ; Entrée tout de suite, avant la fin de la recherche ; essayer aussi sur un son qui a déjà des cues. | Les cues sont posés puis enregistrés avant de passer au suivant ; un son qui a déjà des hot cues n'est pas touché. |
| PSN-4 | Auteur | Windows | « Cues sur tous les sons restants », confirmer, suivre dans Tâches en cours ; refaire en arrêtant avant la fin. | Cues posés sur les sons sans hot cue, enregistrés en une fois à la fin ; arrêté avant la fin : rien n'est écrit. |
| PSN-5 | Auteur | Windows | Bibliothèque ▸ ☰ ▸ « Grilles à vérifier » ; clic droit sur une playlist ▸ Préparer ; Téléchargements ▸ Préparer ; « Prêt pour le set ? » ▸ « Les vérifier ». | Les quatre accès ouvrent la même fenêtre avec le bon nombre de sons ; « Grilles à vérifier » ne prend que les 1ers temps incertains et les tempos qui changent. |

### Liquid (C332)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| STY-35 | Auteur | Windows | Style Liquid, zoom par défaut : lire un son, regarder la Bibliothèque ; puis Grille et cues. | Lecteur environ un quart moins haut, lignes un peu moins hautes, texte 9 pt ; bouton Lecture rond et icônes visibles dans Grille et cues. Autres styles inchangés. |

### Paramètres (C335)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| PAR-7 | Auteur | Windows | Paramètres ▸ Avancé : couper « Compter cet ordinateur dans le signal d'usage », relancer DJSync. | Réglage gardé ; ce PC n'ajoute plus de signal au tableau de bord. |

### Verre très transparent en Liquid (C339)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| STY-36 | Auteur | Windows | Style Liquid, sombre puis clair : Accueil, Bibliothèque, Grille et cues, Paramètres. | Fond doux de la couleur choisie sur toute la fenêtre ; volet, panneau des playlists, cartes, boutons, champs et listes en verre, liseré clair en haut. Rien ne change de place, tout reste lisible. Accueil en haut de page : aucun bandeau ni coupure près du volet ; en défilant, le haut devient flou jusqu'au bord du volet. |
| STY-37 | Auteur | Windows | Bibliothèque : faire défiler une longue playlist sous le lecteur ; ouvrir un clic droit, un sous-menu, une liste déroulante. | Le lecteur laisse reconnaître les lignes dessous (flou léger, comme sur iPhone), déformées près de son bord, et son titre reste lisible ; menus en verre avec ce qu'il y a derrière ; défilement fluide. |
| STY-38 | Auteur | Windows | Luminosité « Noir pur », puis autre couleur d'accent, puis styles Classic, Pro et Analog. | Noir pur : fond noir, halos discrets. Le verre prend la couleur choisie. Les trois autres styles n'ont pas changé. |

### Soutenir le projet (C270)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| SUP-11 | Auteur | Windows | Après l'ouverture du profil GitHub Sponsors : Paramètres ▸ DJSync ▸ « Soutenir DJSync » ; même bouton dans l'Aide (?), onglet Pour commencer. | La page GitHub Sponsors s'ouvre. Aucune relance ailleurs dans l'app. |

### Accueil : tout tient sans défiler, trois panneaux sur une ligne (C340)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| ACC-9 | Auteur | Windows | Ouvrir l'Accueil dans chacun des quatre styles ; puis réduire la fenêtre au minimum, et brancher deux clés en plus de l'ordinateur. | « Transférer et synchroniser », « Préparer les nouveaux sons » et « Mode live » sur une seule ligne, toujours visibles sans défiler. Bibliothèques l'une au-dessus de l'autre (C341), tout l'Accueil tient sans défiler à 1280 × 800. Si la place manque, la ligne des trois panneaux passe au-dessus des bibliothèques. |

### Analyse de l'app, propositions validées sur maquettes (B157, B158, C341 à C349)

Dans les quatre styles (Pro, Classic, Liquid, Analog) ; maquettes : « DJSync : maquettes U1 à U15 ».

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| ACC-10 | Auteur | Windows | Accueil dans les quatre styles, une clé ouverte et l'ordinateur détecté ; puis réduire la largeur de la fenêtre. | Cartes l'une au-dessus de l'autre, nom en grand, infos en clair, boutons à droite (dessous si étroit) : Ouvrir, Analyser, Contrôler la clé, Éjecter. Rien à faire défiler à 1280 × 800. |
| ACC-11 | Auteur, testeur platines | Windows, macOS | « Éjecter » depuis la carte de l'Accueil, puis (clé rebranchée) depuis la carte du volet. | Même résultat que l'ancienne icône : message de fin, clé retirable. Pas de bouton pour la bibliothèque de l'ordinateur. |
| NAV-6 | Auteur | Windows | Volet : Mode live ; puis Transférer depuis l'Accueil ; puis Grille et cues ; puis Retour. | Mode live s'allume sur sa page. Sur Transférer et Grille et cues, rien n'est allumé. Au retour, la page d'avant l'est. |
| LEC-6 | Auteur | Windows | Lancer DJSync sans rien écouter, puis écouter un son, puis Stop. | Une ligne « Aucune lecture » au départ ; lecteur complet dès la première écoute, et il reste. |
| GRI-12 | Auteur | Windows | Grille et cues sur un écran de 1366 × 768 (ou Full HD à 150 %) ; faire défiler la page. | Retour, Grille juste et Enregistrer toujours visibles sur la ligne du titre. |
| GRI-13 | Auteur | Windows | Déplacer un cue, puis Retour : essayer Rester, Enregistrer, puis Quitter sans enregistrer sur un autre son. | « Non enregistré » s'affiche ; chaque choix fait ce qu'il dit. Sans changement, Retour quitte tout de suite. |
| GRI-14 | Auteur | Windows | Son avec plusieurs passages : panneau Passages. | Forme, BPM et origine lisibles en entier ; « → fin » seulement avec une rampe. |
| DIA-1 | Auteur | Windows | Diagnostic ▸ Tout vérifier sur une vraie clé, puis Voir sur chaque ligne, puis Retour. | Trois nombres, mêmes chiffres que dans chaque outil ; Voir ouvre l'outil déjà calculé. |
| DIA-2 | Auteur | Windows | En haut de Diagnostic, choisir la bibliothèque de l'ordinateur ; recommencer en changeant pendant une vérification. | La bibliothèque choisie s'ouvre, ses propres chiffres s'affichent ; la vérification en cours s'arrête proprement. |
| DIA-3 | Auteur | Windows | Corriger les infos ▸ Commencer. | Pour chaque son : pochette, titre, artiste, album, année, genre, avant et après ; ce qui change en couleur. « Chercher autrement » montre le champ. |
| RCH-1 | Auteur | Windows | Rechercher sans rien taper ; faire deux recherches ; revenir ; choisir un son. | Dernières recherches puis renvoi vers Lien ou playlist ; Écouter et Télécharger seulement avec un son choisi. |
| PAR-8 | Auteur | Windows | Paramètres : parcourir les 6 sections, chercher « ffmpeg », ouvrir un lien vers un réglage (bulle export.pdb de l'Accueil). | Tous les réglages d'avant sont là ; couleurs dépliées dans Apparence ; les liens mènent à la bonne carte. |
| TXT-1 | Auteur | Windows | Premier lancement (Revoir l'accueil), page des styles, en français puis en anglais. | Quatre descriptions sans Rekordbox ni iPad. « Contrôler la clé », « Corriger les infos », « Signaler / proposer » partout. |

### Rechercher : boutons au-dessus du lecteur (B159)

En Liquid, la place du lecteur était décidée au premier affichage de la page, quand la liste vide touchait le bas ; la
barre de boutons, affichée ensuite (C344), passait sous le lecteur. Les trois onglets de Rechercher gardent maintenant
toujours cette place. Trouvé avant le tag de la rc.7.

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| RCH-2 | Auteur | Windows | Liquid, DJSync relancé : Rechercher ▸ Lien ou playlist, coller un lien de playlist, Lire le lien ; réduire puis agrandir la fenêtre ; écouter un son. | « Télécharger la sélection » et « Écouter » toujours entiers au-dessus du lecteur, avant et pendant l'écoute. |
| RCH-3 | Auteur | Windows | Liquid, DJSync relancé : taper une recherche depuis l'Accueil, choisir un son ; même chose dans Haute qualité. | « Écouter » et « Télécharger » entiers au-dessus du lecteur. |

### Liquid en Noir pur (B160)

En Liquid, le fond « Noir pur » gardait le fondu et les halos de la couleur choisie derrière le verre : le noir n'était pas vraiment noir. Le fond est maintenant noir pur dans ce cas. Trouvé en filmant la visite, avant le tag de la rc.7.

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| STY-39 | Auteur | Windows | Liquid, luminosité « Noir pur » (B160) : Accueil, Bibliothèque, Paramètres ; puis une autre couleur d'accent ; puis luminosité « Sombre ». | En Noir pur, fond de la fenêtre vraiment noir partout (plus de fondu ni de halos de couleur) ; cartes et volet en verre gris très sombre, texte lisible. En Sombre, fondu et halos de la couleur reviennent. |

### Texte à l'écran (C352) et message sous la page (B161)

Demande de l'auteur avant le tag : choisir combien de texte l'app affiche. Quatre niveaux : Tout (par défaut), Chiffres sans aide, Aide sans chiffres, Peu de texte. « Aide » = les phrases qui expliquent une page, une carte ou un réglage ; « Chiffres » = compteurs, tailles et résumés (« 46 tracks · 1 h 24 min », « 51,2 Go libres », « 6 résultats »). Les titres, les noms des sons et leurs infos, les boutons, les alertes (« 3 sons pas encore analysés ») et les messages restent toujours. Les infobulles gardent leur réglage. Choix dans Paramètres ▸ Général ▸ Aide à l'écran et sur la dernière page de l'accueil. B161 : le message « N téléchargements ajoutés » passait sous la page ouverte ensuite (en Liquid, les boutons de la liste d'analyse le recouvraient).

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| TXT-2 | Auteur | Windows | (remplacé par TXT-4, C353) Paramètres ▸ Général ▸ « Texte à l'écran » : essayer les quatre niveaux, en regardant l'Accueil, une playlist, Rechercher, Téléchargements, Diagnostic et les Paramètres. | Changement immédiat, sans rechargement. « Peu de texte » : plus de phrases d'aide ni de compteurs ; titres, noms et données des sons, boutons et alertes toujours là ; rien ne se chevauche. « Tout » : tout revient. Choix gardé après relance. |
| TXT-3 | Auteur | Windows | (remplacé par TXT-5, C353) Paramètres ▸ Aide ▸ Revoir l'accueil, jusqu'à la dernière page ; choisir « Aide, sans chiffres ». | Le choix est sur la page « Presque prêt », appliqué tout de suite, retrouvé dans les Paramètres. |
| TXT-4 | Auteur | Windows | (C353) Paramètres ▸ Général ▸ « Affichage » : essayer Complet, Essentiel, Minimaliste en regardant l'Accueil, une playlist, Rechercher, Téléchargements, Diagnostic (Vérifier, Fichiers introuvables, Doublons, Corriger les infos) et les Paramètres ▸ Sauvegardes. | Changement immédiat. Essentiel : plus de phrases d'aide, chiffres et détails gardés. Minimaliste : en plus, plus de nombre de sons et de playlists sur les cartes, plus de jauges d'espace ni de tailles, plus de compteurs dans l'arbre de la Bibliothèque, plus de légende des niveaux de sûreté, plus de chemins et de « Dans : … » dans les fichiers introuvables et doublons ; l'alerte « N sons pas encore analysés », les titres, les données des sons, les boutons restent ; rien ne se chevauche. Choix gardé après relance. |
| TXT-5 | Auteur | Windows | (C353) Une version qui avait « Aide, sans chiffres » ou « Chiffres, sans aide » (rc.7 non publiée : modifier `text_density` dans settings.json à "help" puis "metrics"), relancer. | "help" devient Complet, "metrics" devient Essentiel ; la page « Presque prêt » de l'accueil propose les trois niveaux. |
| NOT-1 | Auteur | Windows | Liquid : télécharger une playlist (message « N téléchargements ajoutés »), puis ouvrir Téléchargements tant que le message est affiché. | Le message reste au-dessus de la page : aucun bouton de la liste d'analyse ne passe par-dessus. |

### Nouvelle version alors qu'un ancien DJSync tourne encore (B163)

Constaté au passage à la rc.8 : « An older DJSync is still open… (error 18) », avec le conseil hors sujet « clé pleine ou protégée ». Un ancien DJSync (souvent un processus d'analyse sans fenêtre) gardait des fichiers de `.djsync\app` ouverts ; le lanceur avait déjà effacé la moitié de l'ancienne version avant d'échouer, et le code affiché (18) n'avait pas de rapport. Maintenant : rien n'est effacé tant qu'un programme tourne depuis `.djsync\app` ; le lanceur attend 10 s, puis propose de le fermer ; un fichier encore verrouillé est réessayé 10 s, avec le vrai code et un message juste. À la fermeture, les processus d'analyse sont arrêtés au lieu de finir leur son.

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| DEM-18 | Auteur | Windows | Avec cette version installée, lancer une analyse d'un long son (set), fermer DJSync pendant l'analyse ; Gestionnaire des tâches. | Plus aucun « DJSync.exe » en moins de 3 s après la fermeture. |
| DEM-19 | Auteur | Windows | Ancienne version (rc.8) ouverte, en pleine analyse ; lancer le DJSync.exe de cette version à côté (même dossier, à la place de l'ancien exe). | Écran de mise à jour, puis après 10 s au plus la question « Une ancienne version de DJSync est encore ouverte… La fermer ? ». Oui : l'ancienne se ferme, la mise à jour se fait, DJSync démarre. Non : message « fermez-la (ou redémarrez l'ordinateur) », sans code « error 18 », et l'ancienne version marche toujours. |
