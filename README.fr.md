<p align="center">
  <img src="docs/logos/djsync.png" width="96" alt="Logo de DJSync">
</p>

<h1 align="center">DJSync — export USB Rekordbox gratuit pour platines Pioneer, sans Rekordbox</h1>

<p align="center">
  Trouvez de la musique et mettez-la sur votre clé USB Rekordbox, prête pour les CDJ Pioneer, sans passer par Rekordbox.<br>
  Un seul fichier sur la clé, n'importe quel ordinateur : Windows, macOS, Linux.<br>
  <a href="README.md">English version</a> · <a href="https://pikkol0.github.io/djsync/">Site</a> ·
  <a href="https://github.com/Pikkol0/djsync/releases/latest">Télécharger</a>
</p>

<!-- C257 : boutons de téléchargement direct (dernière stable, noms de fichiers sans version) -->
<p align="center">
  <a href="https://github.com/Pikkol0/djsync/releases/latest/download/DJSync.exe"><img alt="Télécharger pour Windows" height="36" src="https://img.shields.io/badge/T%C3%A9l%C3%A9charger_pour-Windows-7C5CE0?style=for-the-badge&logo=data%3Aimage%2Fsvg%2Bxml%3Bbase64%2CPHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPHBhdGggZmlsbD0iI2ZmZiIgZD0iTTIgMmg5LjV2OS41SDJ6TTEyLjUgMkgyMnY5LjVoLTkuNXpNMiAxMi41aDkuNVYyMkgyek0xMi41IDEyLjVIMjJWMjJoLTkuNXoiLz48L3N2Zz4%3D&logoColor=white"></a>
  <a href="https://github.com/Pikkol0/djsync/releases/latest/download/DJSync-macOS.dmg"><img alt="Télécharger pour macOS" height="36" src="https://img.shields.io/badge/T%C3%A9l%C3%A9charger_pour-macOS-7C5CE0?style=for-the-badge&logo=apple&logoColor=white"></a>
  <a href="https://github.com/Pikkol0/djsync/releases/latest/download/DJSync-Linux-x86_64.tar.gz"><img alt="Télécharger pour Linux" height="36" src="https://img.shields.io/badge/T%C3%A9l%C3%A9charger_pour-Linux-7C5CE0?style=for-the-badge&logo=linux&logoColor=white"></a>
  <br><sub>Dernière version stable, téléchargement direct · Windows 10 / 11 · macOS 14+ puce Apple (bêta) · Linux x86-64 (bêta) · <a href="https://github.com/Pikkol0/djsync/releases">toutes les versions</a></sub>
</p>

<p align="center">
  <img alt="Version" src="https://img.shields.io/badge/version-1.5.1-7C5CE0">
  <img alt="Licence" src="https://img.shields.io/badge/licence-GPL--3.0-informational">
  <img alt="Systèmes" src="https://img.shields.io/badge/syst%C3%A8mes-Windows%20%7C%20macOS%20%7C%20Linux-555">
</p>

<p align="center"><sub>Gratuit, et le reste · <a href="https://github.com/sponsors/Pikkol0">Soutenir DJSync</a></sub></p>

<p align="center"><sub>Merci à Tazyh pour son aide aux tests</sub></p>

---

## Ce que fait DJSync

DJSync est une application **portable** : elle se lance directement depuis la clé USB, sur n'importe quel
ordinateur Windows, macOS ou Linux, sans rien installer. Elle travaille sur une clé exportée par Rekordbox, sur
une clé vierge qu'elle prépare elle-même, et sur la collection Rekordbox de l'ordinateur.

**Trouver la musique**
- **Chercher et télécharger** depuis YouTube Music (résultats pendant la frappe, écoute avant de télécharger),
  ou **coller un lien** : un son ou une playlist Spotify, Deezer, YouTube, SoundCloud, Apple Music, Tidal ou
  Amazon Music. Playlists Spotify de plus de 100 sons : tout sélectionner dans l'application Spotify, copier,
  coller.
- Sources **haute qualité** : fichiers d'origine SoundCloud, Internet Archive, Audius, Soulseek (désactivé par
  défaut), et un dossier surveillé pour vos achats.

**La mettre sur la clé, sans Rekordbox**
- Écrit lui-même la bibliothèque de la clé : `exportLibrary.db` (platines récentes) **et** `export.pdb`
  (anciennes platines), avec pochette et date d'ajout. Ou la **collection Rekordbox de l'ordinateur**
  (`master.db`, Rekordbox 6 / 7, pendant que Rekordbox est fermé).
- **Préparer une clé vierge** en un clic (sans Rekordbox).
- **Transférer et synchroniser des playlists** entre bibliothèques (clé ↔ ordinateur, clé ↔ clé) avec analyse,
  cues et infos des sons.

**Préparer les sons**
- **Analyser** sans Rekordbox : BPM, grille, tonalité (Camelot), formes d'onde Pioneer, en arrière-plan. Les
  sons déjà analysés par Rekordbox ne changent que si vous le demandez.
- **Grille et cues** : corriger la grille (y compris les changements de tempo, passage par passage), poser hot
  cues A à H, boucles et mémoires aux couleurs de Rekordbox.
- **Gérer la bibliothèque** comme un mini Rekordbox : playlists et dossiers, glisser-déposer, filtre harmonique,
  vues de colonnes, lecteur intégré avec forme d'onde.

**Garder une bibliothèque propre**
- **Diagnostic** : doublons (comparés à l'écoute, cues reportés sur la version gardée), fichiers introuvables,
  vraie qualité de chaque fichier avec une meilleure version à télécharger.
- **Corriger les infos** (titre, artistes, album, année, genre, pochette) avec des propositions de Deezer puis
  de YouTube Music, chaque valeur colorée selon sa fiabilité ; les sûrs (ou tout) validés en un clic.

**Avant et pendant le set**
- **« Contrôler la clé »** : la clé vérifiée en quelques secondes pour les platines du lieu, un bouton sur
  chaque problème. **Éjecter** la clé proprement depuis DJSync.
- **Mode live** : un son demandé pendant un set prêt dans Rekordbox ouvert en moins d'une minute (par sa
  bibliothèque *rekordbox xml*), rangé dans la bibliothèque de l'ordinateur après le set.

**Sans risque** : la bibliothèque d'origine de la clé (avant DJSync) est gardée pour toujours, avec des
sauvegardes régulières et une restauration en un clic (`DJSync_Backups/` sur la clé).

Interface en anglais par défaut, traduction française complète (Paramètres ▸ Général), 48 couleurs, fonds
sombre, OLED ou clair, zoom de 80 à 200 %.

> ⚠️ Projet personnel, sans lien avec Pioneer DJ / AlphaTheta. Les formats de la clé sont rétro-conçus :
> **gardez une copie de votre clé** et fermez Rekordbox pendant que DJSync écrit dessus.

## Vidéos

| Courte : DJSync en deux minutes (2 min, 1080p) | Visite complète, page par page (8 min 22, 1080p) | Verticale, pour le téléphone (32 s) |
|---|---|---|
| [![Vidéo courte de DJSync](docs/videos/djsync-short.jpg)](docs/videos/djsync-short.mp4) | [![Visite de DJSync en vidéo](docs/videos/djsync-tour.jpg)](docs/videos/djsync-tour.mp4) | [![Vidéo verticale de DJSync](docs/videos/djsync-vertical.jpg)](docs/videos/djsync-vertical.mp4) |

Cliquez sur une image pour lancer la vidéo, ou regardez-les sur le [site](https://pikkol0.github.io/djsync/#videos-fr).
Voix off en anglais avec sous-titres, bibliothèque de démonstration aux artistes inventés.

## Captures

| Accueil | Bibliothèque |
|---|---|
| ![Accueil de DJSync : la clé USB et la collection Rekordbox de l'ordinateur, raccourcis pour télécharger, analyser, préparer une clé, uniformiser, transférer et mode live](docs/captures/home-fr.png) | ![Bibliothèque de DJSync : playlists à gauche, sons avec BPM et tonalité, lecteur intégré avec forme d'onde](docs/captures/library-fr.png) |

| Grille et cues |
|---|
| ![Grille et cues de DJSync : forme d'onde avec la grille, passages de tempo d'un son live, outils de grille et de passages](docs/captures/grid-fr.png) |

## Télécharger

| Votre ordinateur | Téléchargement |
|---|---|
| **Windows** 10 / 11 | ⬇ [**DJSync.exe**](https://github.com/Pikkol0/djsync/releases/latest/download/DJSync.exe) — un seul fichier |
| **macOS** 14+ (puce Apple) — *bêta* | ⬇ [**DJSync-macOS.dmg**](https://github.com/Pikkol0/djsync/releases/latest/download/DJSync-macOS.dmg) — glissez DJSync sur la clé ou dans un dossier du Mac |
| **macOS** 11+ (Mac Intel) — *bêta*, à partir de la 1.5.1 | ⬇ [**DJSync-macOS-Intel.dmg**](https://github.com/Pikkol0/djsync/releases) (dans les fichiers de la version) |
| **Linux** x86-64 — *bêta* | ⬇ [**DJSync-Linux-x86_64.tar.gz**](https://github.com/Pikkol0/djsync/releases/latest/download/DJSync-Linux-x86_64.tar.gz) |

Mettez-le sur la clé et ouvrez-le : rien à installer sur l'ordinateur, FFmpeg et le moteur JavaScript
nécessaire à YouTube sont inclus. Pas à pas : **[guide d'installation](docs/INSTALL.fr.md)** ·
[toutes les versions](https://github.com/Pikkol0/djsync/releases).

**Mises à jour** : DJSync prévient quand une nouvelle version sort et se met à jour depuis l'application (sous
Windows, seul ce qui a changé est téléchargé). Le moteur de téléchargement (yt-dlp) ne se met jamais à jour
tout seul : quand YouTube change et qu'un téléchargement échoue, DJSync propose une fois d'installer la nouvelle
version (paquet officiel, empreinte SHA-256 vérifiée) ; *Paramètres ▸ Avancé ▸ Moteur de téléchargement* le
fait à la main.

## Premiers pas

D'une clé vide aux platines, en six étapes.

1. **Préparer la clé (une fois)** — Utilisez une clé formatée en FAT32 (ou exFAT pour les platines récentes). Branchez-la : une clé vierge apparaît sur l'Accueil avec **Préparer cette clé**, qui crée le dossier PIONEER que DJSync remplit ensuite (sans Rekordbox ; rien de ce qui est sur la clé n'est touché). Une clé déjà préparée par Rekordbox 6 ou 7 s'ouvre telle quelle.
2. **Chercher et télécharger** — Tapez un titre ou un artiste dans Rechercher (ou collez un lien YouTube, SoundCloud ou Spotify sur l'Accueil), écoutez, puis bouton Télécharger en bout de ligne et choix des playlists.
3. **Analyser** — Les sons téléchargés sont analysés en arrière-plan : BPM, grille, tonalité et formes d'onde, comme Rekordbox. Bibliothèque ▸ Non analysés liste ce qui reste.
4. **Poser ses cues** — Bibliothèque ▸ bouton Grille et cues d'un son : hot cues A à H, boucles et mémoires, grille à ajuster. Rien n'est écrit avant Enregistrer. Pour toute une playlist, « Préparer les nouveaux sons » (Accueil) passe d'un son au suivant avec Entrée.
5. **Vérifier** — L'Accueil dit si la clé est à jour pour les anciennes platines (export.pdb). Le *Diagnostic* (volet de gauche) trouve les doublons et les fichiers introuvables (« Vérifier maintenant » : rien n'est calculé à l'ouverture, les derniers chiffres et leur date sont affichés), et son onglet *Qualité* mesure chaque son et lui cherche une meilleure version (une seule confirmation pour tous les remplacements sûrs) ; son onglet *Un son* retrouve un son et fait tout dessus (infos, doublons, qualité, fichier).
6. **Éjecter** — Appuyez toujours sur Éjecter dans DJSync avant de retirer la clé : tout est écrit et vérifié. Ensuite, branchez-la sur les platines.

## Raccourcis

| Raccourci | Action |
|---|---|
| `Ctrl+K` | Chercher un son ou coller un lien, depuis n'importe où |
| `Ctrl+1` … `Ctrl+9` | Accueil, Rechercher, Bibliothèque, Téléchargements, Diagnostic, Paramètres, Haute qualité, Lien ou playlist, Signaler / proposer |
| `Ctrl+F` | Champ de recherche / filtre de la page |
| `Espace` | Lecture / pause (touches multimédia aussi) |
| `Ctrl+→` / `Ctrl+←` | Son suivant / précédent |
| `Ctrl` `+` / `−` / `0` | Zoom avant / arrière / normal |
| `F1` | Aide |

Sur macOS, `Cmd` au lieu de `Ctrl`. Le bouton **Raccourcis et aide** de l'application contient un petit guide.

## Confidentialité

Pas de compte, pas de serveur, rien n'est envoyé sur votre musique. **Signal d'usage (depuis la 1.4.5)** : une
fois par jour, DJSync télécharge un tout petit fichier joint à sa release GitHub, et GitHub compte les
téléchargements. Le nom du fichier dit seulement le système, si c'est la première fois et si la dernière session
s'est fermée normalement : aucun identifiant, rien de votre bibliothèque. Les compteurs des fonctions utilisées
restent sur votre ordinateur et ne sont joints qu'à « Envoyer mes logs » (*Signaler / proposer*).

## Retours et tests

Dans l'application, *Signaler / proposer* envoie un signalement (avec le journal si vous voulez) ou un simple message. Idées :
proposez et votez dans les [Discussions GitHub](https://github.com/Pikkol0/djsync/discussions). Testeurs
recherchés, surtout **avec de vraies platines** (CDJ / XDJ) : **[guide du testeur](docs/TESTING.fr.md)**.

Historique des versions, notes techniques et contribution : voir le [README anglais](README.md).

## Licence

Copyright (C) 2026 Pikkol0. DJSync est un logiciel libre sous [licence GPL version 3](LICENSE) : vous pouvez
l'utiliser, l'étudier, le partager et le modifier ; une version modifiée distribuée doit rester sous GPL, avec
son code source et cette mention de droits d'auteur. **Le nom DJSync et son logo ne sont pas couverts par la
GPL** : une version modifiée doit porter un autre nom et dire qu'elle est tirée de DJSync (voir
[NOTICE.md](NOTICE.md)).

## FAQ

- **Comment mettre de la musique sur une clé USB sans Rekordbox ?** DJSync écrit lui-même la bibliothèque
  Rekordbox de la clé (`exportLibrary.db` pour les platines récentes, `export.pdb` pour les anciennes, formes
  d'onde ANLZ), depuis une application portable qui se lance directement depuis la clé.
- **Existe-t-il une alternative gratuite à Rekordbox pour CDJ / XDJ ?** Pour préparer une clé : oui. DJSync est
  gratuit et libre (GPL-3.0), sans compte, sans abonnement et sans serveur.
- **Comment mettre des sons YouTube ou SoundCloud dans Rekordbox ?** Cherchez ou collez un lien (YouTube,
  SoundCloud, playlists Spotify ou Deezer) : DJSync télécharge, renseigne les tags, analyse (BPM, tonalité,
  grille, cues) et ajoute les sons à la clé ou à la collection Rekordbox de l'ordinateur.
- **Peut-on analyser BPM, tonalité et grille sans Rekordbox ?** Oui, sur l'ordinateur, et on peut corriger la
  grille et poser hot cues, boucles et mémoires dans DJSync.
