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

Fiches codées : C256, C257, C258, B138, C265, C266, B139 (PR #84 à #94) ; **C271, C284** (retours de test de la rc.1).
Tests automatiques : `tests/test_v145_ui.py` (C271, C284).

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

### Retours : un seul formulaire (C271)

Remplacent RET-1 et RET-2 de la rc.1 (carte « Écrire un message » retirée).

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| RET-3 | Tous | Windows | Retours : regarder la page. | Un seul formulaire (remarques, e-mail, infos techniques, **un seul bouton Envoyer**) ; plus de carte « Écrire un message » ; en bas, une section repliée « Test sur platines ». |
| RET-4 | Tous | Windows | Type de la remarque : « Message » ; écrire un texte sans objet ; Envoyer. | En passant à « Message », la case des infos techniques se décoche et une phrase d'aide apparaît ; « 1 remarque envoyée. Merci ! » ; mail « [DJSync …] Message: <première ligne> » **sans journal joint**. |
| RET-5 | Tous | Windows | Type « Message », Envoyer sans rien écrire. | « Écrivez au moins une remarque avant d'envoyer. », rien n'est envoyé. |
| RET-6 | Tous | Windows | Une remarque « Message » puis « + Ajouter une remarque » (Bug) ; supprimer le bug. | Avec le bug, la case des infos techniques se recoche ; après sa suppression (que des messages), elle se décoche. |
| RET-7 | Auteur | Windows | Ouvrir « Test sur platines », écrire une note, « Envoyer le journal ». | La section s'ouvre (flèche vers le bas) avec l'aide, la note, la case des fichiers de la clé et son bouton ; mail « Logs » comme avant (journal, rapport de la clé, compteurs). Fermée à la prochaine ouverture de la page. |

### Uniformiser : pré-rempli par Deezer, validation en masse (C284)

UNI-1 à UNI-5 (rc.1) sont **refaits** sur la rc.2, avec les attendus ci-dessous pour ce qui a changé.

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| UNI-6 | Tous | Windows | Diagnostic ▸ Uniformiser, « Tous les sons », attendre la fin ; regarder un son « douteux » trouvé sur Deezer (étiquette « Douteux », note « Correspondance Deezer incertaine »). | Tous les champs de la ligne « Après » sont remplis avec le résultat Deezer (titre, artistes et invités, album, année, genre, pochette), en **orange**, non validés ; un son « sûr » : mêmes champs, en vert. Un titre avec une version (« Extended Mix », « Remix ») garde sa version si Deezer ne l'a pas. |
| UNI-7 | Tous | Windows | Même page : ordre de la liste. | Les douteux en tête, puis ceux tirés du titre seulement, puis les sûrs. |
| UNI-8 | Tous | Windows | Ligne « Valider en masse » : « Valider les sûrs (n) ». | Confirmation avec le nombre de sons et de champs changés ; après « Valider », ces sons quittent « À revoir », « Enregistrer les sons validés (n) » compte en plus ; les nombres des boutons se mettent à jour. |
| UNI-9 | Tous | Windows | « Valider aussi les douteux trouvés sur Deezer (n) », confirmer ; puis Ctrl+Z. | n = sûrs + douteux trouvés sur Deezer (pas ceux de YouTube ni des règles seules) ; Ctrl+Z remet **tout le lot** dans « À revoir ». |
| UNI-10 | Tous | Windows | Retoucher un champ d'un son affiché, puis « Tout valider (n) », confirmer, puis « Enregistrer ». | La retouche est gardée (pas la proposition) ; tous les sons à revoir sont validés ; l'enregistrement fait sa sauvegarde comme avant et les infos apparaissent dans la Bibliothèque. |

## rc.3

Fiches codées : C285 (retours de test de la rc.2 sur la page Retours : RET-3 à RET-7 OK, disposition à revoir) ;
B140 (SPO-2 KO en rc.2 : 1945 liens collés lus comme une liste « Artiste - Titre », tous « Introuvable »).
Tests automatiques : `tests/test_v145_ui.py` (`test_c251_…`, `test_c271_c285_…`, `test_spo2_…`).

### Retours : envoi rattaché à la remarque, journal toujours ouvert (C285)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| RET-8 | Auteur | Windows | Ouvrir Retours. | E-mail, « Joindre les informations techniques » et **Envoyer** sont en bas de la remarque (même cadre, sous un trait fin), pas dans une boîte à part : on comprend qu'Envoyer envoie ce qu'on vient d'écrire. |
| RET-9 | Auteur | Windows | « Ajouter une autre remarque », puis supprimer la 2e. | L'envoi passe sous la dernière remarque, puis revient sous la 1re ; rien ne disparaît. Après un envoi réussi, il est sous la nouvelle remarque vide. |
| RET-10 | Auteur | Windows | Bas de la page. | « Envoyer mon journal » toujours ouvert (plus de section « Test sur platines » repliée), sans fond noir autour du texte, plus compact (titre et aide sur une ligne, note et bouton sur une ligne, case des fichiers dessous) ; l'aide parle de tout problème ou test, pas seulement des platines. |
| RET-11 | Auteur | Windows | Écrire une note, « Envoyer le journal ». | Mail « Logs » comme avant (journal, rapport de la clé, compteurs). |

### Liens Spotify collés : fichiers locaux et épisodes (B140)

Cause probable : une seule ligne qui n'était pas un lien de **son** (fichier local de la playlist,
`open.spotify.com/local/…`, ou épisode de podcast) faisait prendre toute la liste pour du texte. Désormais un
fichier local est gardé (artiste, titre et durée lus dans le lien), un épisode est sauté (compté dans
« n liens illisibles ») ; une ligne qui n'est pas un lien Spotify est notée dans le journal.

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| SPO-4 | Auteur | Windows | Refaire SPO-2 avec la même playlist (1945 sons). | Tâche « Liens Spotify » dans le volet, puis les sons avec leur titre et leur artiste (plus des liens en rouge « Introuvable ») ; correspondances cherchées comme d'habitude. Si des liens sont sautés : message « n liens illisibles ». |
| SPO-5 | Auteur | Windows | Si SPO-4 reste KO : Retours ▸ Envoyer mon journal juste après. | Le journal contient la ligne « Pasted Spotify links: line … is not a Spotify link » : elle dit quelle ligne bloque. |

## Stable

Fiche codée : C286 (retour de test de SPO-2 : fonctionne, mais rien ne s'affichait avant la fin de la tâche ou son
arrêt). Décision de l'auteur : correctif localisé, **stable directe** sans rc.4 ; la suite complète tourne en
parallèle de la release.
Tests automatiques : `tests/test_v145_ui.py` (`test_c286_…`).

### Liens Spotify collés : affichage au fil de la lecture (C286)

| # | Qui | Plateformes | Comment | Attendu |
|---|---|---|---|---|
| SPO-6 | Auteur | Windows | Coller les liens de la grande playlist (SPO-2), « Chercher ». | Les sons apparaissent par paquets pendant la lecture (« Lecture des liens Spotify : x/n sons lus · correspondances y/x… ») et leurs correspondances arrivent aussitôt, sans attendre la fin. |
| SPO-7 | Auteur | Windows | Pendant la lecture, arrêter la tâche « Liens Spotify » dans le volet. | Les sons déjà lus restent, avec leurs correspondances ; on peut télécharger la sélection. |
| SPO-8 | Auteur | Windows | Pendant la lecture, cocher ou décocher des sons déjà affichés. | Les cases restent telles quelles quand de nouveaux sons arrivent ; le défilement ne saute pas. |
