# Scénarios de test — DJSync 1.4.5

Numérotation : thème en 3 lettres + n° (voir `revues/numerotation-tests.md`) ; dans le suivi : « 145 · TRA-1 ».
Règle : un test OK sous Windows est validé ; Mac et Linux seulement pour un point qui leur est propre.

## rc.1

Fiches codées : B137, C252, C253, C254, C255, C243, C244, C245, C246, C249, C250, C251.
Non codées : B118 (mesure à la tour), C107 (clé passée sur platines), C247 et C248 (tâches du projet, hors app),
V01 et C163 (après validation de la rc).
Tests automatiques : `tests/test_v145.py`, `tests/test_v145_ui.py`.

### Transfert de playlists (B137)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| TRA-1 | Auteur | Windows | Sur la clé, un son **non analysé** avec année et genre, dans une playlist. Accueil ▸ Transférer vers l'ordinateur (réglage « Analyser après téléchargement » de l'ordinateur actif). | Le son arrive analysé (BPM, tonalité, grille) dans Rekordbox, avec son année et son genre. |
| TRA-2 | Auteur | Windows | Même chose avec « Copier vers… » (menu d'une playlist), de l'ordinateur vers la clé. | Idem sur la clé ; un son déjà analysé garde sa grille (pas de nouvelle analyse). |
| TRA-3 | Auteur | Windows | Réglage « Analyser après téléchargement » coupé pour l'arrivée, refaire TRA-1 avec un autre son. | Le son arrive sans analyse (comme avant) ; « Analyser maintenant » le propose. |
| TRA-4 | Auteur | Windows | Après un transfert où un BPM manquait encore : Retours ▸ Envoyer mes logs. | Le journal dit pourquoi l'analyse n'a pas été reprise (« Analysis files of … not read » ou « No analysis to carry over »). |
| TRA-5 | Auteur | Windows | (spec B137) Dans Rekordbox, noter (4 étoiles), colorer, mettre un label et un commentaire « intro longue » à un son ; le transférer de l'ordinateur vers la clé ; ouvrir la clé dans Rekordbox (Device Library). | Note, couleur, label et commentaire présents (commentaire : lien d'origine puis « · intro longue », sans doublon). Un son déjà noté à l'arrivée garde sa note. |

### Uniformiser (C252, C253, C254)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| UNI-1 | Tous | Windows | Diagnostic ▸ Uniformiser, « Tous les sons », attendre la fin. | Sous l'intro, une légende : sûre (vert), incertaine (orange), tirée du titre (gris), modifiée par vous (accent). Chaque valeur proposée a la couleur de sa source (texte et cadre), le détail en bulle. |
| UNI-2 | Tous | Windows | Retoucher un champ à la main ; puis la flèche « revenir ». | Le champ passe à la couleur d'accent ; « revenir » remet la valeur d'avant. |
| UNI-3 | Tous | Windows | « Tout chercher sur Internet ». | Une tâche dans le volet (pause, arrêt) ; seuls les sons pas « sûrs » sont recherchés ; les cartes affichées se mettent à jour une à une. Sans aucun son à revoir : message « déjà une correspondance sûre ». |
| UNI-4 | Tous | Windows | Un son introuvable sur Deezer (titre de vidéo YouTube peu connu), puis UNI-3. | « Correspondance YouTube Music incertaine (x %) » ; valeurs en orange, **non cochées** : rien ne change sans validation. |
| UNI-5 | Tous | Windows | Hors ligne, UNI-3. | Pas d'erreur ; les propositions restent celles tirées du titre. |

### Spotify de plus de 100 sons (C255)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| SPO-1 | Auteur | Windows | Lien d'une playlist Spotify de plus de 100 sons dans Rechercher ▸ Lien ou playlist. | « Spotify ne donne que les 100 premiers sons sur n », puis la marche à suivre Ctrl+A / Ctrl+C. |
| SPO-2 | Auteur | Windows | Dans l'app Spotify : ouvrir la playlist, Ctrl+A, Ctrl+C ; coller dans le champ, « Chercher ». | Tâche « Liens Spotify » dans le volet (progression, arrêt) ; tous les sons apparaissent (pas de limite), puis la recherche des correspondances comme d'habitude. |
| SPO-3 | Testeur Mac | Mac | SPO-2 avec Cmd+A, Cmd+C. | Idem (un lien par ligne). |

### Signal d'usage et compteurs (C243–C246, C249)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| USA-1 | Auteur | Windows | Release v1.4.5-rc.1 publiée. | 12 fichiers `usage-<système>-<new|back>-<ok|crash>.txt` joints à la release. |
| USA-2 | Auteur | Windows | Lancer l'exe de la rc.1, attendre 1 min ; le lendemain, relancer. | Le compteur de téléchargements de `usage-windows-new-ok.txt` monte de 1 le premier jour, celui de `usage-windows-back-ok.txt` le lendemain ; un seul signal par jour. |
| USA-3 | Auteur | Windows | Fermer DJSync par le Gestionnaire des tâches, relancer le lendemain. | C'est `usage-windows-back-crash.txt` qui monte. |
| USA-4 | Tous | Windows | Aide ▸ Premiers pas. | Paragraphe « Signal d'usage (aucune donnée personnelle) » clair ; « Proposer une idée » ouvre les Discussions GitHub (catégorie Idées). |
| USA-5 | Auteur | Windows | Utiliser quelques pages, puis Retours ▸ Envoyer mes logs. | Le rapport contient « Feature counters … » (view.search, task.copy…). |

### Retours (C251)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| RET-1 | Tous | Windows | Retours ▸ Écrire un message : « Mon expérience », un texte, Envoyer. | « Message envoyé. Merci ! » ; mail « [DJSync …] Message (experience): … » sans journal joint. |
| RET-2 | Tous | Windows | Envoyer sans texte. | « Écrivez d'abord un message. », rien n'est envoyé. |

## rc.2

### Libellé « Ready for the set? » (C256)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| SET-1 | Tous | Windows | Interface en anglais : Accueil (sous-titre de « Prepare a drive »), carte de la clé, panneau des tâches, rapport. | « Ready for the set? » partout, plus aucun « gig » ; en français, « Prêt pour le set ? » inchangé. |

### Boutons de téléchargement du README (C257)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| DLB-1 | Auteur | Navigateur | Page du dépôt sur GitHub (README anglais), puis README français : regarder les trois boutons sous le titre et cliquer sur chacun. | Trois boutons violets « Download for / Télécharger pour » avec le logo du système (Windows compris) ; chaque clic télécharge directement le fichier de la dernière stable (DJSync.exe, DJSync-macOS.dmg, DJSync-Linux-x86_64.tar.gz), sans passer par la page des versions. |

### Remerciements plus discrets

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| MER-1 | Auteur | Windows + navigateur | README anglais et français sur GitHub ; dans l'app : écran d'accueil du premier lancement, page Retours, Paramètres ▸ DJSync. | README : toujours en haut, sous les badges, une seule ligne en petit, sans emoji. App : rien à l'accueil ni dans Retours ; dans Paramètres ▸ DJSync, une ligne en gris clair, sans emoji. |

### README remanié

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| RDM-1 | Auteur | Navigateur | Lire le README anglais puis le français sur GitHub, de haut en bas ; cliquer sur les liens (installation, testeur, Discussions, vidéos). | Ordre : présentation, vidéos, captures, téléchargement, premiers pas, raccourcis, confidentialité, retours ; en anglais ensuite historique, feuille de route, partie développeurs ; FAQ à la fin (avant Contributing, Credits, License en anglais). Rien de faux ni de périmé ; aucun lien cassé (Discussions : une fois ouvertes). |
| RDM-2 | Auteur | Navigateur | Captures du README (anglais puis français) et du site. | Captures de la 1.4.5 (Accueil, Bibliothèque, Grille et cues), dans la langue du README ; bibliothèque de démonstration aux artistes inventés. |

### Paternité et nom (C258)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| COP-1 | Auteur | Windows + navigateur | Paramètres ▸ DJSync (anglais puis français) ; README (Licence), NOTICE.md, pied de page du site. | « Copyright © 2026 Pikkol0 » et la phrase sur le nom DJSync partout ; NOTICE.md présent à côté de LICENSE dans le dossier de l'app. |

### Clé exportée par Rekordbox : compteur vide (B138)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| DOU-B138-1 | Auteur | Windows | Clé dont la bibliothèque a été exportée par Rekordbox : Doublons ▸ un groupe ▸ corriger le titre ou l'artiste du son gardé ▸ Fusionner. | La fusion se fait (plus d'erreur « invalid literal for int() ») ; titre corrigé, doublons retirés des playlists et de la clé. |
| DOU-B138-2 | Auteur | Windows | Même chose en reportant les cues d'un doublon (« Garder les cues de… »). | Les cues arrivent sur le son gardé ; si leur écriture échoue (clé retirée pendant l'opération), aucun doublon n'est supprimé. |
| DOU-B138-3 | Auteur | Windows | Sur cette clé : éditer les infos d'un son (titre, année), changer note / couleur / commentaire. | Aucune erreur ; Rekordbox voit les changements. |

### Étoile GitHub et popularité (C265, C266)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| STA-1 | Auteur | Navigateur (ordinateur + téléphone) | Site après publication : en-tête, menu du téléphone, section Installation. | Bouton « ★ Star on GitHub » / « Étoile sur GitHub » avec le nombre d'étoiles du jour ; il ouvre le dépôt. |
| STA-2 | Auteur | Navigateur | Cliquer sur un bouton Télécharger (en-tête de page, carte d'un système, bas de page). | Le téléchargement part ; un bandeau « Merci d'avoir téléchargé DJSync ! » propose l'étoile ; une seule fois par visite ; la croix le ferme. |
| STA-3 | Auteur | GitHub | Le lendemain : Actions ▸ Pages. | Une publication planifiée a tourné ; le compteur du site suit les étoiles du dépôt. |
| STA-4 | Auteur | GitHub + navigateur | Créer la variable `GOATCOUNTER_CODE` (Settings ▸ Secrets and variables ▸ Actions ▸ Variables), relancer Pages, ouvrir le site, cliquer Télécharger et l'étoile. | Le tableau GoatCounter montre la visite, la provenance et les événements `download-…` / `star-…`. Sans la variable : aucun script GoatCounter dans la page. |
| STA-5 | Auteur | GitHub | Créer le secret `STATS_TOKEN`, puis Actions ▸ Stats ▸ Run workflow. | Branche `stats` avec `popularity.json` (étoiles, téléchargements, vues, sites référents dont le site) ; sans le secret : une note « STATS_TOKEN is not set », rien d'écrit. B139 : plus d'erreur 403 sur la liste des étoiles (lue avec le jeton intégré d'Actions). |
| STA-6 | Auteur | Navigateur | Guide ▸ Confidentialité (EN et FR). | La mention GoatCounter (sans cookie, sans donnée personnelle) remplace « ni cookie ni pistage ». |
