# Dorganizer

Dorganizer est un compagnon Windows tout-en-un pour Dofus : basculez rapidement entre vos clients Dofus et vos onglets de navigateur, ouvrez vos sites enregistrés via raccourcis globaux, scannez vos pierres d’âme dans Dofus Unity en français et synchronisez vos captures (ou utilisez Fast Farm) avec MetaMob. L’interface est disponible en français et en anglais.

**[Télécharger la dernière version](https://github.com/dofuis/archiscanner/releases/latest) · [Guide utilisateur complet](docs/guide-utilisateur.md) · [Installer l’extension navigateur](docs/guide-utilisateur.md#installer-lextension) · [English](README.en.md)**

## Fonctionnalités principales

| Fonction | Ce qu’elle fait |
| --- | --- |
| **Comptes et onglets** | Basculez entre vos clients Dofus Unity/Rétro et les onglets Chrome/Edge sélectionnés, assignez un raccourci direct par onglet ou utilisez la roue radiale. |
| **Raccourcis vers des pages du navigateur** | Enregistrez des URL avec un raccourci global pour retrouver un onglet ouvert ou ouvrir la page si elle est fermée. |
| **Scanner de pierres d’âme** | Recherche automatiquement les monstres dans l’inventaire ou la banque, compte les pierres et quantités visibles, puis affiche un récapitulatif vérifiable. |
| **Synchronisation MetaMob** | Compare les quantités scannées à une quête MetaMob active et permet de remplacer ou d’ajouter au stock avec prévisualisation. |
| **Fast Farm** | Survolez une pierre d’âme capturée après combat, appuyez sur un raccourci, vérifiez la détection OCR et ajoutez la capture directement à MetaMob. |

## Télécharger et lancer sous Windows

1. Téléchargez `Dorganizer-v1.2.2-Windows-x64.zip` depuis les [dernières versions](https://github.com/dofuis/archiscanner/releases/latest) et extrayez tout le dossier dans un emplacement fixe (en gardant `Dorganizer.exe`, `_internal/` et `browser-extension/` ensemble).
2. Double-cliquez sur `Dorganizer.exe`. Sur **Bienvenue**, connectez votre clé API MetaMob ou choisissez **Continuer hors ligne** pour utiliser le basculeur et les scans hors ligne.
3. Pour utiliser les onglets et raccourcis navigateur, [installez l’extension `browser-extension/` incluse](docs/guide-utilisateur.md#installer-lextension) une fois dans Chrome ou Edge.

## Fonctionnement du scan de pierres d’âme

1. Cliquez sur **Positionner les zones** (ou **Ajuster les zones** dans le panneau flottant). Placez le cadre doré sur le champ de recherche Dofus et le cadre vert autour de la grille visible, puis cliquez sur **Terminé**.

   ![GIF montrant comment placer les cadres de scan dans Dofus](assets/guides/position-boxes.gif)

2. Créez un scan, choisissez les archimonstres, les boss ou les deux, sélectionnez les étapes puis cliquez sur **Lancer le scan**. Gardez le champ et la grille visibles pendant que Dorganizer recherche et compte les pierres.

   ![GIF montrant l’enregistrement des zones et l’ouverture de l’écran de scan](assets/guides/save-areas.gif)

Consultez le [guide utilisateur complet](docs/guide-utilisateur.md) pour le détail du basculeur, des raccourcis par onglet, de Fast Farm et de la synchronisation MetaMob.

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

Double-cliquez sur **Run Dorganizer Source.vbs** ou exécutez `.\.venv\Scripts\python.exe app.py`.

## Créer un exécutable

`build-windows.bat` crée `dist/Dorganizer/Dorganizer.exe` et place `browser-extension` à côté. Ce script requiert Windows 64 bits, Python 3.12 et Tesseract OCR 64 bits installé.

## Soutien et mentions tierces

- **Soutenir** : [Soutenir Dorganizer sur Ko-fi](https://ko-fi.com/nix818) (également accessible depuis le bouton **Soutenir** dans l’application).
- **Mentions des composants tiers** : Consultez [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) pour les licences de Tesseract OCR et du module Dosoft (de LuframeCode, licence Apache 2.0) intégré et adapté.

## Avertissement

Dorganizer est un outil indépendant, non officiel et non affilié à Ankama ni à MetaMob. Utilisez-le dans le respect des règles du jeu et des services utilisés.
