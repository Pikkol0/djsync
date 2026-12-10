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
