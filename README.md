# Photomaton et trombinoscope du Chouet'Bike Club

Ce dépôt contient tout le nécessaire pour réaliser le trombinoscope du staff du CBC :

1. une **page web « photomaton »** ([photomaton.chouetbikeclub.fr](https://photomaton.chouetbikeclub.fr)), où chaque membre prend son portrait sur son téléphone ;
2. un **script Google Apps Script**, qui reçoit chaque portrait et l'envoie par email à support@chouetbikeclub.fr ;
3. un **script Python** (`generer_trombinoscope.py`), qui assemble toutes les photos dans un PDF d'une page.

## Contenu du dépôt

| Fichier | Rôle |
|---|---|
| `index.html` | La page photomaton (tout le code est dans ce fichier). |
| `logo-cbc.png` | Logo du club, affiché sur la page et repris dans le PDF. |
| `CNAME` | Nom de domaine de GitHub Pages : `photomaton.chouetbikeclub.fr`. |
| `Code.gs` | Script Google Apps Script (version générique, à renseigner). |
| `generer_trombinoscope.py` | Génère le PDF du trombinoscope. |
| `corrections.csv` | (Facultatif) Corrige les noms et fonctions dans le PDF. |
| `couleurs.json` | Noms, ordre et couleurs des groupes du PDF. |
| `.gitignore` | Exclut `.DS_Store`, `.venv/` et `__pycache__/`. |

`Code.gs` est une version générique sans information personnelle. La version renseignée (adresse, code) tourne dans le projet Apps Script du compte Google du club (voir l'étape 2).

---

## 1. La page photomaton

### Parcours d'un membre

1. Il ouvre le lien sur son téléphone. La caméra frontale s'ouvre avec un ovale pour cadrer le visage. Il peut aussi choisir une photo existante.
2. Il prend la photo. **Le fond est supprimé directement sur le téléphone**, avec MediaPipe Selfie Segmentation chargé depuis cdn.jsdelivr.net. La photo n'est envoyée à aucun service de détourage. Si le détourage échoue, la photo garde son fond.
3. Le portrait s'affiche sur la couleur du pôle. Le membre saisit son **prénom** et son **nom de famille** dans deux champs séparés, puis coche **un ou plusieurs rôles** : Président, Vice-président, Secrétaire, Trésorière, Responsable organisation des événements, Membre du comité, Commission sportive ou Moniteur.
4. Il appuie sur **« Valider et envoyer »**. Le portrait part vers le script Google, qui l'envoie par email.

Le fichier envoyé est nommé `CBC__Prénom__Nom__Poste__pole1+pole2.png` (accents conservés), par exemple `CBC__Hélène__Le-Gall__Tresoriere__bureau+sportive.png`. Le script PDF lit ce nom pour récupérer le prénom, le nom, la fonction et les groupes. Pour corriger une personne, on peut renommer le fichier en respectant ce format. L'ancien format `CBC__Prénom-Nom__Poste__groupes.png` est encore lu (le premier mot est alors pris comme prénom).

### Réglages

Les réglages se trouvent en haut du `<script>` de `index.html`, dans le bloc `CONFIG` :

- `endpoint` : l'URL `/exec` du script Google. Si elle est vide, la page ouvre à la place le menu de partage du téléphone (Mail, WhatsApp…).
- `code` : un code partagé, qui doit être identique dans le script Google. Il évite les envois indésirables.
- `contact` : l'adresse affichée quand le menu de partage est utilisé.

La liste des rôles se modifie dans `ROLES`, et les pôles avec leurs couleurs dans `POLES`.

### Mise en ligne (GitHub Pages)

La page est publiée par GitHub Pages depuis la branche `main` du dépôt `avanobberghen/photomaton-cbc`. Le domaine est défini dans `CNAME`. La caméra ne fonctionne qu'en `https://`, ce que GitHub Pages fournit.

Pour publier une modification :

```bash
git add index.html          # et les autres fichiers modifiés
git commit -m "Description de la modification"
git push
```

La page est à jour au bout d'une à deux minutes. Sur le téléphone, rechargez-la pour voir la nouvelle version.

---

## 2. Le script Google (envoi par email)

Une page statique ne peut pas envoyer un email avec une pièce jointe. Un petit script Google Apps Script, déployé en application web, s'en charge.

### Le code (`Code.gs`)

Le code se trouve dans [`Code.gs`](Code.gs). Avant de le déployer, renseignez trois réglages en haut du fichier, **dans l'éditeur Apps Script uniquement** (ne commitez pas vos valeurs) :

- `EMAIL_DEST` : l'adresse qui reçoit les portraits (pour le club, support@chouetbikeclub.fr) ;
- `CODE` : la même valeur que `CONFIG.code` dans `index.html` ;
- `DOSSIER_ID` (facultatif) : l'identifiant d'un dossier Google Drive, pour garder une copie de chaque photo.

La fonction `testEnvoi` permet de vérifier l'envoi depuis l'éditeur, sans passer par la page.

### Déployer (ou redéployer)

1. Ouvrez [script.google.com](https://script.google.com) et le projet du photomaton, ou créez un « Nouveau projet » et collez le contenu de `Code.gs` en renseignant les réglages.
2. Cliquez sur **Déployer**, puis **Nouveau déploiement**. Choisissez le type **Application Web**, l'exécution en tant que **Moi** et l'accès pour **Tout le monde**. Acceptez les autorisations demandées par Google.
3. Copiez l'URL qui se termine par `/exec` et collez-la dans `endpoint` de `index.html`, puis publiez la page.

**Après chaque modification du code** : allez dans **Déployer**, puis **Gérer les déploiements**. Cliquez sur ✏️, choisissez **Version : Nouvelle version**, puis **Déployer**. L'URL `/exec` ne change pas. Sans cette étape, l'ancien code continue de tourner.

### Si l'email n'arrive pas

- La page affiche « envoyé » même si Google refuse la requête, car elle ne peut pas lire sa réponse. Il faut donc vérifier côté Google.
- Dans Apps Script, menu **Exécutions** : chaque envoi doit y apparaître comme `doPost`, avec son éventuelle erreur. S'il n'y a rien, vérifiez l'URL `endpoint` et l'accès « Tout le monde ».
- Vérifiez le dossier spam de support@chouetbikeclub.fr et la boîte « Envoyés » du compte Google.
- Gmail limite les envois à environ 100 emails par jour avec un compte gratuit.

---

## 3. Générer le trombinoscope PDF

### Ranger les photos

Enregistrez les pièces jointes reçues sur support@ **sans les renommer** dans le dossier Nextcloud :

```
~/Library/CloudStorage/Nextcloud-chouetbikeclub.frama.space-Alexandre/Divers/Trombinoscope/Photos
```

Le dossier `Trombinoscope` ne contient que les photos et les PDF générés. Le script reste dans ce dépôt.

### Installation (une seule fois)

```bash
cd ~/Dev/photomaton-cbc
python3 -m venv .venv
.venv/bin/pip install Pillow
```

### Lancer la génération

```bash
cd ~/Dev/photomaton-cbc
.venv/bin/python generer_trombinoscope.py
```

Sans argument, le script lit les photos dans `Trombinoscope/Photos` sur Nextcloud et écrit le PDF dans `Trombinoscope`. Vous pouvez aussi indiquer d'autres dossiers :

```bash
.venv/bin/python generer_trombinoscope.py "dossier/des/photos" "dossier/du/pdf"
```

Le script crée `Trombinoscope Chouet'Bike Club AAAA-MM-JJ.pdf`. Si un PDF existe déjà pour ce jour, il ajoute ` (2)`, ` (3)`… et n'écrase rien. Les photos d'origine ne sont jamais modifiées.

### Ce que fait le script

- Il lit les photos nommées `CBC__…png`. Les autres fichiers sont ignorés.
- Il remet les accents des rôles connus (`Tresoriere` devient « Trésorière »…) et trie les personnes par ordre alphabétique.
- Il affiche sous le titre la date de génération.
- Il place tout le monde sur une page A4, avec le logo, le titre, une légende des groupes et une vignette par personne, colorée selon son ou ses groupes.
- Il ajuste le nombre de colonnes au nombre de personnes.

### Réglages (en haut de `generer_trombinoscope.py`)

- `TITRE`, `NOM_PDF` : le titre de la page et le nom du fichier.
- `DOSSIER_TROMBI`, `DOSSIER_PHOTOS`, `DOSSIER_SORTIE` : les dossiers Nextcloud utilisés par défaut.
- `GROUPES` : les groupes, leur ordre et leurs couleurs. **Plus simple : modifiez `couleurs.json`** (à côté du script), qui remplace ces valeurs. Chaque groupe a un `id` (celui du nom de fichier du photomaton), un `nom` affiché et une `couleur` au format `#rrggbb` ; `autre` est la couleur utilisée pour une personne sans groupe connu. Relancez ensuite le script. `ALIAS` rattache d'anciens noms de groupes à un groupe actuel (par exemple `bureau` vers `comite`).
- `ROLES` : la correspondance entre les noms de fichiers sans accents et les libellés affichés.
- `DPI` : la qualité d'impression (200 par défaut).

### Corriger un nom (`corrections.csv`)

Le nom du fichier perd les accents et les espaces. Pour corriger l'affichage d'une personne, créez `corrections.csv` **à côté du script**, avec des colonnes séparées par des `;` :

```
fichier;prenom;nom;fonction
CBC__Helene-Le-Gall__Secretaire__bureau.png;Hélène;Le Gall;Secrétaire
```

Seules les colonnes remplies remplacent les valeurs lues dans le nom du fichier.

---

## Récapitulatif du processus

1. Envoyez le lien https://photomaton.chouetbikeclub.fr au staff, par email ou WhatsApp.
2. Chaque membre prend son portrait et l'envoie. L'email arrive sur support@chouetbikeclub.fr.
3. Enregistrez les pièces jointes dans `Trombinoscope/Photos` sur Nextcloud.
4. Lancez `generer_trombinoscope.py`. Le PDF daté apparaît dans `Trombinoscope`.
5. Après toute modification de la page ou du script, faites `git add`, `git commit` puis `git push`.
