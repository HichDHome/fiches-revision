# Fiches-Révision — application standalone

Application **générique** de fiches de révision + « Encyclo » (glossaire
qui apprend). Chaque utilisateur choisit **sa discipline** au premier
lancement (psychologie, administration systèmes et réseaux, droit…) et
entraîne l'application avec ses propres documents.

## Installation (un simple utilisateur)

1. Dézipper le paquet (ou cloner le dépôt).
2. Double-cliquer sur `installateur\Installer-Fiches-Révision.bat`.
3. L'installeur :
   - installe Python si nécessaire (avec tkinter, silencieux) ;
   - installe les dépendances (roues locales hors ligne si présentes
     dans `installateur\wheels\`, sinon depuis PyPI, une seule fois) ;
   - copie l'application dans `%LOCALAPPDATA%\Fiches-Révision\app` ;
   - installe le skin Rainmeter « Fiches-Révision » dans `Documents\Rainmeter\Skins` ;
   - propose d'installer Rainmeter s'il est absent (téléchargement officiel) ;
   - crée les raccourcis Bureau + Menu Démarrer ;
   - propose de lancer l'application.

Ensuite : au premier lancement, choisir sa discipline, puis nourrir
l'Encyclo — PDF, Word (.docx/.doc), OneNote (.one) ou texte, plusieurs
documents à la fois pour une seule fiche. Chaque fiche générée est
sauvegardée automatiquement (.docx + .json) et enrichit le glossaire.

## Préparer un paquet 100 % hors ligne (optionnel)

Sur une machine connectée :

    powershell -ExecutionPolicy Bypass -File installateur\telecharger_roues.ps1
    powershell -ExecutionPolicy Bypass -File installateur\creer_paquet.ps1

Le ZIP obtenu installe tout sans connexion (sauf Python/Rainmeter, qui
sont téléchargés par l'installeur s'ils manquent).

## Confidentialité

Aucun contenu de document n'est stocké dans le dépôt ni partagé :
mémoire et paramètres vivent dans `%LOCALAPPDATA%\Fiches-Révision`.

## Désinstallation

`powershell -ExecutionPolicy Bypass -File installateur\desinstalleur.ps1`
(ajouter `-Purge` pour supprimer aussi la mémoire).
