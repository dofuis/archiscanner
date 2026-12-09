# ArchiScanner

ArchiScanner est une application Windows pour compter les pierres d’âme visibles dans l’inventaire ou la banque de Dofus Unity en français, puis vérifier et synchroniser les quantités avec une quête MetaMob. Elle automatise la recherche des monstres et évite de recompter chaque pierre à la main. L’interface est disponible en français et en anglais ; le français est la langue par défaut pour les nouvelles installations.

**[Télécharger la dernière version](https://github.com/dofuis/archiscanner/releases/latest) · [English](README.en.md)**

## Ce que fait l’application

- Lance une recherche Dofus pour chaque archimonstre, boss et étape sélectionnés.
- Compte les pierres d’âme et les quantités affichées dans la grille visible, sans faire défiler l’inventaire.
- Enregistre les scans et permet de les reprendre, de les vérifier ou de les corriger.
- Compare les quantités scannées au stock d’une quête MetaMob, signale les monstres absents de la quête et affiche un aperçu avant envoi.
- Permet de remplacer le stock MetaMob par le total scanné (zéros compris) ou d’ajouter ce total au stock existant.
- Fast Farm lit le nom d’une pierre d’âme survolée, demande la quantité capturée et l’ajoute à la dernière quête MetaMob choisie.

Si votre inventaire réel ne correspond plus à MetaMob, vous pouvez rescanner vos pierres et remplacer les quantités de la quête à partir du résultat vérifié, au lieu de ressaisir chaque archimonstre manuellement.

## Télécharger et lancer sous Windows

Téléchargez `ArchiScanner.exe` depuis les [dernières versions](https://github.com/dofuis/archiscanner/releases/latest), puis double-cliquez sur le fichier. L’exécutable contient Python, ses dépendances et le moteur OCR de Fast Farm. Les scans, positions des zones et portraits téléchargés sont enregistrés dans `%LOCALAPPDATA%\ArchiScanner`. La clé API est conservée séparément dans le Gestionnaire d’identifiants Windows.

### Lancer depuis le code source

Installez Python 3.12 pour Windows avec le lanceur Python. Dans PowerShell, ouvrez le dossier ArchiScanner et lancez :

```powershell
py -m pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File prepare-tesseract.ps1
py app.py
```

Pour les lancements suivants, vous pouvez aussi double-cliquer sur `run.bat`.

## Connecter MetaMob

Sur l’écran d’accueil, ouvrez MetaMob, puis **Paramètres → Clé API**. Générez ou copiez votre clé et collez-la dans ArchiScanner. Après connexion, l’application charge vos quêtes MetaMob en cours et affiche les choix de serveur et de quête. Elle actualise les quêtes toutes les cinq minutes lorsque l’écran MetaMob est ouvert ; vous pouvez aussi les actualiser manuellement. Vous pouvez utiliser une clé déjà enregistrée dans le Gestionnaire d’identifiants Windows ou scanner hors ligne sans compte MetaMob.

## Premier scan

1. Cliquez sur **Positionner les zones de scan** à l’écran de configuration ou sur **Ajuster les zones** dans le panneau flottant. Déplacez chaque cadre par son centre et redimensionnez-le par un bord ou un coin. Placez le cadre doré sur le champ de recherche modifiable et le cadre vert autour de toute la grille visible. Cliquez sur **Terminé** pour enregistrer les zones.

   ![GIF montrant comment placer les cadres de scan dans Dofus](assets/guides/position-boxes.gif)

2. Créez un scan nommé avec les archimonstres, les boss ou les deux, puis choisissez les étapes de quête. Cliquez sur **Démarrer le scan**. Un compte à rebours de trois secondes vous laisse passer sur Dofus ; vous pouvez mettre le scan en pause ou régler sa vitesse avec **− / +** dans la mini-fenêtre, de 0,8× à 1,2× la vitesse normale. L’application clique sur le champ de recherche et compte les pierres et leurs quantités visibles. Gardez le champ et la grille visibles : le scan ne fait pas défiler l’inventaire.

   ![GIF montrant l’enregistrement des zones et l’ouverture de l’écran de scan](assets/guides/save-areas.gif)
3. Mettez le scan en pause depuis le panneau flottant, puis reprenez une session enregistrée ou modifiez la sélection. **Mettre à jour** remplace les quantités vérifiées, **Ajouter** les cumule et **Ignorer les anciens résultats** recommence avec un compte vide.
4. Ouvrez un scan enregistré pour voir ses quantités d’archimonstres et de boss, le reprendre ou passer à MetaMob. Une quantité visible égale à zéro est un résultat scanné ; un monstre non scanné n’a pas de ligne.
5. Connectez votre clé API, choisissez une quête en cours par serveur et personnage, puis sélectionnez les scans à envoyer, même partiels. L’aperçu montre les quantités **Actuelles**, **Scannées** et **Après envoi**, et signale les monstres absents de la quête. **Remplacer les quantités** remplace le stock MetaMob par le total scanné, zéros compris. **Ajouter au stock** ajoute le total scanné aux quantités existantes.

La progression des sessions et la position des zones sont enregistrées dans `data/state.json`. Après avoir rouvert l’application, cliquez sur **Reprendre** pour continuer. La clé MetaMob est conservée dans le Gestionnaire d’identifiants Windows. Si une synchronisation est interrompue, l’aperçu permet de réessayer avec les mêmes quantités finales.

## Fast Farm

Ouvrez **Fast Farm** sur l’écran de configuration, choisissez une combinaison avec Ctrl, Alt ou Windows, puis enregistrez votre raccourci global. Choisissez ensuite une quête MetaMob dans l’écran de synchronisation ; Fast Farm enregistre cette dernière quête choisie comme destination. Après un combat, survolez la pierre d’âme puis utilisez le raccourci. Fast Farm lit localement le texte de la zone autour du curseur et ouvre une petite fenêtre sans bordure pour vérifier ou corriger le monstre détecté et saisir le nombre de pierres capturées. La quantité est ajoutée directement au stock MetaMob de la quête choisie. L’historique Fast Farm est conservé dans l’application. Les captures d’écran restent sur votre ordinateur et ne sont pas envoyées à MetaMob.

Les modèles d’icônes fournis ont été vérifiés à partir des captures d’inventaire disponibles. Les autres thèmes Dofus, variantes de pierres, échelles d’interface et dispositions de banque nécessitent une vérification en jeu.

## À venir

La prochaine mise à jour portera sur la prise en charge du scan des archimonstres et des boss dans d’autres langues de Dofus.

## Soutenir le projet

Le bouton **Soutenir** ouvre [ArchiScanner sur Ko-fi](https://ko-fi.com/nix818).

## Créer l’exécutable Windows

Sur Windows 64 bits avec Python 3.12, lancez `build-windows.bat`. Le script installe les dépendances de compilation dans `.venv`, télécharge Tesseract OCR et son modèle français dans `build/`, puis crée `dist/ArchiScanner.exe`. Tesseract est inclus dans l’exécutable pour Fast Farm ; les données locales et le cache des portraits restent exclus. Voir [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) pour les licences OCR.

## Avertissement

- Ce projet est un outil indépendant et non officiel, sans affiliation avec Ankama ou MetaMob.
- Vous êtes responsable de l’utilisation des fonctions d’automatisation et de scan ainsi que du respect des règles du jeu et des plateformes.
- Utilisez cet outil à vos risques. Les mainteneurs ne sont pas responsables des problèmes liés aux comptes, aux données ou aux services.
