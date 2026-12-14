# Guide complet de Dorganizer

Ce guide suit les libellés de l’interface française. Le menu **English / Français** change la langue de la fenêtre principale. Le basculeur possède son propre réglage de langue.

## Par où commencer

| Je veux… | Où aller |
| --- | --- |
| Basculer entre mes comptes Dofus | Ouvrez **Comptes et onglets**. Le basculement Dofus seul fonctionne sans extension ni clé MetaMob. |
| Basculer entre Dofus et le navigateur | [Installez l’extension](#installer-lextension), puis ouvrez [Comptes et onglets](#basculer-entre-dofus-et-le-navigateur). |
| Retrouver une page Web avec un raccourci | Installez l’extension, puis [enregistrez un raccourci de page](#enregistrer-un-raccourci-de-page). |
| Compter mes pierres d’âme | [Préparez un scan](#scanner-les-pierres-dâme). |
| Envoyer des quantités vérifiées à une quête | Ouvrez la [synchronisation MetaMob](#synchroniser-un-scan-avec-metamob). |
| Enregistrer des captures après un combat | Utilisez [Fast Farm](#enregistrer-des-captures-avec-fast-farm). |

### Lancer l’application sous Windows

- **Si vous avez une archive Windows**, extrayez-la dans un dossier permanent. Laissez **Dorganizer.exe** et **browser-extension** dans ce dossier, puis lancez l’exécutable. Le dépôt source contient les fichiers du programme et de l’extension.
- **Si vous avez le dépôt source**, suivez [l’installation du README](../README.md#lancer-depuis-le-code-source). Une fois l’environnement Python prêt, lancez **Run Dorganizer Source.vbs**.
- Sur **Bienvenue**, utilisez **Voir les instructions MetaMob** pour trouver les instructions relatives à la clé API. Choisissez **Connecter et continuer** pour vérifier votre clé ou **Continuer hors ligne** pour scanner ou basculer sans compte MetaMob. Vous pourrez connecter votre compte plus tard.
- Windows peut demander une autorisation à l’ouverture de **Comptes et onglets**. Gardez la fenêtre principale ouverte ou réduite pour utiliser les raccourcis navigateur et les onglets dans le cycle.

| Bouton de la barre principale | Action |
| --- | --- |
| **Comptes et onglets** | Ouvre le basculeur Dofus et navigateur. |
| **■ Arrêter** à côté | Demande l’arrêt du basculeur lancé par la fenêtre principale. Si son icône reste dans la zone de notification, faites un clic droit puis choisissez **Quitter**. |
| **Afficher le scanner / Masquer le scanner** | Affiche ou masque les deux cadres et le panneau flottant. Ce changement met le scan actif en pause. |
| **English / Français** | Change la langue de la fenêtre principale. |
| **Soutenir le projet d’origine** | Ouvre le Ko-fi du projet ArchiScanner d’origine. |

## Installer l’extension

Répétez l’installation dans chaque profil Chrome ou Edge où vous souhaitez utiliser l’extension.

1. Lancez Dorganizer. Sur l’accueil, dépliez **Raccourcis vers des pages du navigateur**, puis cliquez sur **Ouvrir le dossier de l’extension**. Gardez cette fenêtre de l’Explorateur ouverte pour retrouver le bon dossier.
2. Dans la barre d’adresse, ouvrez **chrome://extensions** sous Chrome ou **edge://extensions** sous Edge.
3. Activez le **Mode développeur** et cliquez sur **Charger l’extension non empaquetée**. Le navigateur peut afficher ce bouton en anglais sous le nom **Load unpacked**.
4. Sélectionnez le dossier **browser-extension**, celui qui contient **manifest.json**. Validez avec **Sélectionner un dossier**. Vérifiez que la carte **Dorganizer Page Switcher** est activée. Laissez le dossier à cet emplacement.
5. Gardez Dorganizer ouvert. L’association est automatique lorsque l’application peut écrire son fichier d’association dans le dossier installé. Pour vérifier, ouvrez **Détails → Options de l’extension** depuis la carte de l’extension dans le navigateur.
6. Si l’association automatique échoue, copiez le **code d’association local** affiché dans Dorganizer. Dans les options de l’extension, ouvrez **Manual pairing fallback**, collez le code dans **Pairing code**, puis cliquez sur **Pair with Dorganizer**. La clé API MetaMob se saisit uniquement dans les champs de connexion à MetaMob de l’application.

Pour vérifier l’installation, ouvrez un vrai onglet Web, puis **Comptes et onglets**. Sa liste affiche les onglets du navigateur connecté utilisé le plus récemment. Si la liste est vide, ramenez d’abord le navigateur au premier plan, attendez quelques secondes, puis vérifiez de nouveau.

**Mettre l’extension à jour.** Si le dossier est toujours au même endroit, cliquez sur **Recharger** dans la page des extensions après avoir remplacé ses fichiers. Si le dossier a changé d’emplacement, chargez le nouveau dossier non empaqueté.

Aide officielle des navigateurs [Chrome](https://developer.chrome.com/docs/extensions/get-started/tutorial/hello-world) · [Microsoft Edge](https://learn.microsoft.com/fr-fr/microsoft-edge/extensions-chromium/getting-started/extension-sideloading)

## Enregistrer un raccourci de page

Ce raccourci retrouve un site et peut l’ouvrir si son onglet a été fermé. Pour viser un onglet ouvert précis, utilisez le bouton bleu du basculeur.

1. Dans **Raccourcis vers des pages du navigateur**, cliquez sur **＋ Ajouter une page et un raccourci**.
2. Collez l’adresse complète en **https://** ou **http://**.
3. Cliquez sur le champ de raccourci et pressez **Ctrl**, **Alt** ou **Windows** avec une lettre, un chiffre, une touche de fonction ou une touche de navigation prise en charge. **Maj** peut compléter la combinaison.
4. Cliquez sur **Enregistrer**, lisez le message d’état, puis testez le raccourci depuis une autre application. Chaque page doit avoir sa propre combinaison. **×** supprime la ligne et son raccourci.

La recherche dans les navigateurs connectés ignore le protocole, **www**, les paramètres, l’ancre et la barre finale. Elle peut aussi trouver une sous-page du chemin enregistré. Si plusieurs onglets correspondent, l’application privilégie le plus récemment utilisé. Si les extensions confirment l’absence de résultat, le navigateur par défaut ouvre la page. En cas de recherche non confirmée, l’application affiche un message et évite d’ouvrir un doublon.

## Basculer entre Dofus et le navigateur

1. Ouvrez Dofus et les onglets Web à utiliser, puis cliquez sur **Comptes et onglets**.
2. Choisissez **Unity** ou **Rétro**, selon votre client Dofus. Cochez les clients et onglets à inclure. Les nouveaux onglets sont décochés par défaut. Une case ajoute ou retire immédiatement la ligne du cycle.
3. Les touches par défaut sont **Tab** pour **Précédent** et **²** pour **Suivant** sur AZERTY français. Si votre clavier ne possède pas **²**, cliquez sur le bouton bleu de **Suivant** et définissez une touche disponible. Le cycle parcourt les clients Dofus actifs dans leur ordre, puis les onglets cochés. Il revient au début ou à la fin lorsque nécessaire.
4. Après un changement de fenêtre réussi, le basculeur se masque dans la zone de notification. **F10** ou l’icône de la zone de notification permet de le rouvrir.

### Les boutons de chaque ligne

| Dans la colonne des onglets | Action |
| --- | --- |
| Case à cocher | Ajoute ou retire l’onglet du cycle. |
| Bouton bleu **Aucun** ou raccourci affiché | Cliquez, puis pressez une combinaison avec **Ctrl**, **Alt** ou **Maj**. Une fois enregistré, le raccourci active cet onglet précis, même si la case est décochée. **Échap** annule la saisie. |
| **×** rouge | Efface le raccourci direct de cet onglet. |
| **↗** vert | Active cet onglet immédiatement. |
| Contour de la ligne | Indique l’onglet actif signalé par le navigateur. |

| Dans la colonne des clients Dofus | Action |
| --- | --- |
| Case près du personnage | Active ou retire le client du groupe filtré. |
| Menu numéroté | Place le client à une position précise. |
| **▲ / ▼** | Déplace le client d’une position. |
| **T1 / T2** | Change l’équipe du client. |
| **☆ / 🌟** | Désigne le chef ciblé par le raccourci **Chef**. |
| **✖** rouge | Ferme immédiatement ce client Dofus. |
| Menu de classe | En mode Rétro, change la classe affichée du personnage. |

### Les autres commandes du basculeur

| Contrôle | Action |
| --- | --- |
| **Raccourcis ON / OFF** | Active ou désactive les raccourcis globaux du basculeur. |
| **OFF** | Quitte le basculeur. |
| **Tuto** | Ouvre une confirmation de tutoriel. Cette version ne définit pas d’adresse vidéo. |
| **ALL / Team 1 / Team 2** | Filtre les clients Dofus actifs. Les onglets gardent leur propre sélection. |
| **Unity / Rétro** | Change le type de clients Dofus détectés. |
| **Auto-Focus** en Rétro | Permet le focus automatique après une notification prise en charge. |
| **Volume** | Règle le volume de la roue radiale. |
| **Reset Settings** | Demande une confirmation, puis rétablit les paramètres et raccourcis par défaut. |
| **Fermer Team** | Ferme les clients actifs du groupe sélectionné. |
| **Rafraîchir** | Recherche à nouveau les clients Dofus. Les onglets s’actualisent en arrière-plan. |
| **Trier Barre Windows** | Masque puis réaffiche brièvement les fenêtres Dofus dans l’ordre configuré. |
| **Bulles** | Affiche ou masque les infobulles. |
| **Journal debug** | Ouvre le journal local du basculeur. |
| **Cacher l’UI** ou croix de la fenêtre | Masque la fenêtre tout en laissant le basculeur tourner. |
| Menu de l’icône de notification | **Afficher/Cacher**, **Trier Barre Windows**, **Rafraîchir** et **Quitter**. |

Les boutons bleus des six commandes clavier modifient leurs raccourcis. Leur croix rouge efface le raccourci. Avec des paramètres neufs, les touches sont **Tab**, **²**, **F1**, **F10**, **F5** et **F12**, respectivement pour **Précédent**, **Suivant**, **Chef**, **Afficher UI**, **Rafraîchir** et **Quitter**.

- Dans **Paramètres**, activez la **roue de focus**, changez son raccourci ou effacez-le avec **✖**, puis réglez la **langue**, la **disposition du clavier** et le moteur de notifications. Changer de moteur demande un redémarrage. **Fermer** referme ce panneau. Pour utiliser la roue, maintenez son raccourci (par défaut **Alt + clic gauche**), pointez un client, puis relâchez.
- L’**engrenage à côté de Comptes actifs** ouvre les raccourcis avancés. Le mode **Cycle** vise une position du cycle combiné. Le mode **Bind** vise un personnage Dofus actif par son nom. Le **Préfixe global** ajoute le modificateur sélectionné. Cliquez sur un bouton bleu pour définir la touche, **✖** pour l’effacer, puis **Enregistrer les raccourcis**. Les raccourcis par défaut du mode Cycle vont de **Ctrl+F1** à **Ctrl+F8**.

## Scanner les pierres d’âme

1. Dans Dofus Unity en français, ouvrez l’inventaire ou la banque. Gardez le champ de recherche et la grille visibles.
2. Cliquez sur **Positionner les zones**. Placez le cadre doré au centre du champ de recherche. Redimensionnez le cadre vert autour de toute la grille visible, puis cliquez sur **Terminé**. [Démonstration du placement des cadres](../assets/guides/position-boxes.gif).
3. Saisissez le **nom du scan** et cochez **Archimonstres**, **Boss**, ou les deux. Dépliez les **étapes de la quête** et choisissez celles à scanner. **Effacer les étapes** retire la sélection. **Toutes les étapes** coche toutes les étapes.
4. Cliquez sur **Créer le scan**, puis **Lancer le scan**. Revenez dans Dofus pendant le compte à rebours de trois secondes. L’application saisit les noms et lit les pierres et quantités visibles. Laissez les zones en place. L’application ne fait pas défiler la grille.
5. Utilisez **Pause** pour reprendre la main. **Reprendre** revient au point enregistré. Si le programme le demande, choisissez **Reprendre** ou **Recommencer** pour la sélection.

| Contrôle | Action |
| --- | --- |
| **Régler les zones / Terminé** dans le panneau flottant | Met en pause, affiche les cadres réglables, puis enregistre leur position. |
| **Pause / Reprendre** et **− / +** | Contrôlent le scan et règlent sa vitesse entre **0,8× et 1,2×**. |
| **Ouvrir l’application** | Met en pause et ramène la fenêtre principale. |
| **Modifier la sélection de monstres** | Change les types ou étapes. Validez avec **Appliquer la sélection** ou fermez avec **Annuler**. Si un mode est demandé, **Mettre à jour** remplace les quantités revérifiées, **Ajouter** les cumule et **Effacer les anciens résultats** vide les résultats précédents de la session. |
| **Voir les résultats** | Affiche les quantités. Un zéro affiché a été vérifié. Un monstre non scanné n’a pas de ligne de résultat. |
| **Continuer vers MetaMob** | Ouvre les commandes de synchronisation pour préparer un envoi. |
| **Retour aux sessions / Scans enregistrés** | Ouvre la liste. Sélectionnez un scan enregistré pour revoir ses résultats. |
| **Reprendre / commandes du scan** | Revient des résultats aux commandes de ce scan. |
| **Supprimer le scan** | Demande une confirmation avant d’effacer la session locale. |

## Synchroniser un scan avec MetaMob

1. Cliquez sur **Continuer vers MetaMob**, collez votre clé API MetaMob et sélectionnez **Connecter MetaMob**. Sélectionnez le **serveur** puis la **quête MetaMob**. **Actualiser les quêtes** recharge la liste. **Changer de clé API** permet de saisir une autre clé.
2. Dans **Scans à envoyer**, cochez tous les scans à combiner, y compris des scans partiels. Cliquez sur une ligne pour examiner ce qu’elle contient.
3. Sélectionnez **Remplacer les quantités** pour appliquer le total scanné, zéros compris, ou **Ajouter au stock** pour l’ajouter au stock existant. Par exemple, un stock de **5** et un scan de **2** donnent respectivement **2** ou **7**.
4. Cliquez sur **Prévisualiser les modifications**. Comparez **Actuel**, **Scanné** et **Après envoi**, et vérifiez les monstres signalés comme absents de la quête. Cliquez sur **Envoyer à MetaMob** pour valider ou **Annuler** pour fermer l’aperçu. **Retour aux détails du scan** revient aux résultats.
5. Après un envoi interrompu, **Réessayer** reprend le plan en attente. **Abandonner** efface l’opération en attente. Vérifiez la quête si vous ne savez pas si la première demande est arrivée.

## Enregistrer des captures avec Fast Farm

1. Dépliez **Fast Farm** sur l’accueil. Saisissez votre clé API MetaMob si nécessaire et cliquez sur **Charger les quêtes**. Choisissez **Serveur Fast Farm** puis **Quête à mettre à jour**. Cette cible est indépendante de celle d’un envoi de scan.
2. Cliquez dans le champ de raccourci, pressez **Ctrl**, **Alt** ou **Windows** avec une touche prise en charge, puis cliquez sur **Enregistrer le raccourci**. Vérifiez la cible et le raccourci dans la ligne d’état.
3. Après un combat, survolez la pierre d’âme et pressez le raccourci. Dans la fenêtre qui s’ouvre, choisissez ou corrigez le monstre, saisissez la quantité **Capturées**, puis cliquez sur **Ajouter à MetaMob** ou appuyez sur Entrée depuis le champ de quantité. **Annuler** ferme la fenêtre.
4. La quantité est ajoutée directement à la quête. Vérifiez la colonne **Résultat** de l’historique. L’historique est regroupé par session d’application et affiche le nombre de lectures lancées.
5. Double-cliquez sur une ligne récente pour corriger le monstre ou la quantité. Vérifiez la cible d’origine, puis enregistrez. Pour une ligne déjà envoyée, la correction ajuste la quête d’origine.

## Dépannage et données locales

| Problème | À vérifier |
| --- | --- |
| L’extension refuse de se charger | Extrayez les fichiers et sélectionnez le dossier qui contient **manifest.json** avec **Charger l’extension non empaquetée**. |
| Les onglets n’apparaissent pas | Laissez la fenêtre principale ouverte, activez l’extension dans le bon profil, vérifiez l’association et passez une fois au premier plan sur le navigateur. |
| Le raccourci ne réagit pas | Vérifiez **Raccourcis ON**, la combinaison affichée et les conflits Windows. Si votre clavier n’a pas **²**, changez le raccourci **Suivant**. |
| Une fenêtre est ignorée dans le cycle | Vérifiez sa case, le choix **Unity / Rétro** et le filtre d’équipe. Rafraîchissez les clients Dofus et décochez les onglets indisponibles. |
| Le raccourci de page ouvre un doublon | Vérifiez l’adresse enregistrée et que le profil du navigateur qui contient l’onglet est connecté. |
| Les quantités sont incorrectes | Repositionnez les cadres, gardez toute la grille visible, puis essayez un scan court à vitesse plus faible avant de synchroniser. |
| Une quête MetaMob n’apparaît pas | Utilisez **Actualiser les quêtes** ou **Charger les quêtes** et vérifiez le compte et le serveur. |

En mode source, les scans utilisent **data/state.json**. La version Windows empaquetée et le basculeur utilisent le dossier existant **%LOCALAPPDATA%\ArchiScanner**, avec les réglages du basculeur dans **Dosoft**. La clé MetaMob est conservée dans le Gestionnaire d’identifiants Windows. L’analyse de la zone Fast Farm se fait localement et le navigateur dispose de son propre code d’association.
