# Dorganizer

Dorganizer est une application Windows pour basculer entre les clients Dofus et les onglets du navigateur, compter les pierres d’âme dans Dofus Unity en français et synchroniser les captures avec MetaMob.

**[Guide utilisateur complet](docs/guide-utilisateur.md) · [Installer l’extension](docs/guide-utilisateur.md#installer-lextension) · [English](README.en.md)**

## Choisissez ce que vous voulez faire

| Fonction | Où cliquer |
| --- | --- |
| Basculer entre Dofus et les onglets ouverts | **Comptes et onglets**. Cochez les clients et onglets à parcourir. Le bouton bleu attribue un raccourci direct à un onglet. |
| Ouvrir ou retrouver un site enregistré | **Raccourcis vers des pages du navigateur**. Enregistrez l’adresse et sa combinaison de touches. |
| Compter vos pierres d’âme | **Positionner les zones → Créer le scan → Lancer le scan**. Vérifiez les résultats avant tout envoi. |
| Envoyer un scan à une quête | **Continuer vers MetaMob → Prévisualiser les modifications → Envoyer à MetaMob**. |
| Enregistrer une capture immédiatement | **Fast Farm**. Choisissez votre quête cible et un raccourci, puis utilisez-le en survolant une pierre. |

Installez l’extension dans chaque profil Chrome ou Edge utilisé. Le guide explique l’association automatique ou manuelle, la mise à jour et le test après installation.

## Lancer depuis le code source

Installez Python 3.12 pour Windows, avec le lanceur Python. Dans PowerShell, ouvrez le dossier du dépôt et exécutez :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Pour le scanner et Fast Farm, installez Tesseract OCR 64 bits avant de préparer son modèle français :

```powershell
powershell -ExecutionPolicy Bypass -File .\prepare-tesseract.ps1
```

Double-cliquez sur **Run Dorganizer Source.vbs** ou exécutez **.\.venv\Scripts\python.exe app.py**. Le [guide](docs/guide-utilisateur.md) explique l’écran de bienvenue et chaque fonctionnalité. Le menu **English / Français** change la langue de la fenêtre principale.

## Créer un exécutable

**build-windows.bat** crée **dist/Dorganizer.exe** et le dossier **browser-extension** à côté. Ce script requiert Windows 64 bits, Python 3.12 et Tesseract OCR 64 bits installé. Cette branche publie le code source et les guides.

## Crédits

Dorganizer est basé sur [ArchiScanner](https://github.com/dofuis/archiscanner) et [Dosoft de LuframeCode](https://github.com/LuframeCode/dosoft). Consultez les [mentions des composants tiers](THIRD_PARTY_NOTICES.md). **Soutenir le projet d’origine** ouvre le Ko-fi du projet ArchiScanner d’origine.

Dorganizer est un outil indépendant. Utilisez-le dans le respect des règles du jeu et des services utilisés.
