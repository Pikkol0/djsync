<p align="center">
  <img src="docs/logos/djsync-violet_light.png" width="96" alt="Logo de DJSync">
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
  <br><sub>Dernière version stable, téléchargement direct · Windows 10 / 11 · macOS 11+ Apple silicon (bêta) · Linux x86-64 (bêta) · <a href="https://github.com/Pikkol0/djsync/releases">toutes les versions</a></sub>
</p>

<p align="center">
  <img alt="Version" src="https://img.shields.io/badge/version-1.4.5-B79CFF">
  <img alt="Licence" src="https://img.shields.io/badge/licence-GPL--3.0-informational">
  <img alt="Systèmes" src="https://img.shields.io/badge/syst%C3%A8mes-Windows%20%7C%20macOS%20%7C%20Linux-555">
</p>

<p align="center"><sub>
  Un grand merci à Tazyh pour son aide aux tests.
</sub></p>

---

## Pourquoi DJSync ?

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

## Ce que fait DJSync

- **Chercher et télécharger** depuis YouTube Music, ou **importer un lien** Spotify, YouTube, SoundCloud ou
  Deezer (un son ou une playlist) ; sources de meilleure qualité (fichiers d'origine SoundCloud, Internet
  Archive, Audius, Soulseek en option). Playlists Spotify de plus de 100 sons : tout sélectionner dans
  l'application Spotify, copier, coller : tous les sons sont lus.
- **Écrire directement dans la bibliothèque de la clé** (OneLibrary et `export.pdb`), ou dans la collection
  Rekordbox de l'ordinateur (`master.db`, Rekordbox 6 / 7, pendant que Rekordbox est fermé).
- **Analyser** les sons sans Rekordbox : BPM, grille, tonalité (Camelot), formes d'onde Pioneer.
- **Gérer la bibliothèque** : playlists et dossiers, glisser-déposer, ordre des sons, filtre harmonique,
  lecteur intégré, doublons, qualité supposée des fichiers, dossier surveillé pour vos achats.
- **Uniformiser** les infos des sons (titre, artistes, album, année, genre, pochette) avec des propositions de
  Deezer puis de YouTube Music, chaque valeur colorée selon sa fiabilité (sûre, incertaine, tirée du titre,
  modifiée par vous), validées son par son.
- **Transférer et synchroniser des playlists** (clé ↔ ordinateur, clé ↔ clé, ou dans les deux sens) avec tout ce
  qui accompagne un son : analyse, cues, année, genre, note, couleur, label et commentaire ; un son pas encore
  analysé l'est à l'arrivée.
- **« Prêt pour le set ? »** : la clé vérifiée en quelques secondes pour les platines du lieu, un bouton sur
  chaque problème.
- **Sauvegarder et restaurer** en un clic : l'état d'origine de la clé (avant DJSync) est gardé pour toujours.
- **Mode live** (1.4.4) : un son demandé pendant un set, Rekordbox ouvert, prêt dans Rekordbox en moins d'une
  minute par sa bibliothèque *rekordbox xml* (téléchargé, analysé, grille et cues) ; rangé dans la bibliothèque de
  l'ordinateur après le set, Rekordbox fermé.

Interface en anglais par défaut, traduction française complète (Paramètres ▸ Général).

> ⚠️ Projet personnel, sans lien avec Pioneer DJ / AlphaTheta. Les formats de la clé sont rétro-conçus :
> **gardez une copie de votre clé** et fermez Rekordbox pendant que DJSync écrit dessus.

## Vidéos

| Visite complète, page par page (7 min 41, 1080p, sous-titres) | Courte : DJSync en moins de deux minutes (1 min 44, verticale) |
|---|---|
| [![Visite de DJSync en vidéo](docs/videos/djsync-tour.jpg)](docs/videos/djsync-tour.mp4) | [![Vidéo courte de DJSync](docs/videos/djsync-short.jpg)](docs/videos/djsync-short.mp4) |

Cliquez sur une image pour lancer la vidéo. Voix off en anglais avec sous-titres, bibliothèque de démonstration aux
artistes inventés.

## Télécharger

| Votre ordinateur | Téléchargement |
|---|---|
| **Windows** 10 / 11 | ⬇ [**DJSync.exe**](https://github.com/Pikkol0/djsync/releases/latest/download/DJSync.exe) — un seul fichier |
| **macOS** 11+ (Apple silicon) — *bêta* | ⬇ [**DJSync-macOS.dmg**](https://github.com/Pikkol0/djsync/releases/latest/download/DJSync-macOS.dmg) |
| **Linux** x86-64 — *bêta* | ⬇ [**DJSync-Linux-x86_64.tar.gz**](https://github.com/Pikkol0/djsync/releases/latest/download/DJSync-Linux-x86_64.tar.gz) |

Mettez-le sur la clé et ouvrez-le : rien à installer sur l'ordinateur, FFmpeg et le moteur JavaScript
nécessaire à YouTube sont inclus. Pas à pas : **[guide d'installation](docs/INSTALL.fr.md)** ·
**[guide du testeur](docs/TESTING.fr.md)** · [toutes les versions](https://github.com/Pikkol0/djsync/releases).

**Signal d'usage (depuis la 1.4.5, aucune donnée personnelle).** Une fois par jour, DJSync télécharge un tout petit fichier joint à sa release GitHub ; GitHub compte les téléchargements. Le nom du fichier dit seulement le système, si c'est la première fois et si la dernière session s'est fermée normalement. Aucun identifiant, rien de votre bibliothèque. Les compteurs des fonctions utilisées restent sur votre ordinateur et ne sont joints qu'à « Envoyer mes logs ».

Historique des versions, notes techniques et contribution : voir le [README anglais](README.md).
