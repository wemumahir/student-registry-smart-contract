# Registre des étudiants — Application Web3

Application qui enregistre le **nom** et le **prénom** des étudiants directement sur une
blockchain, puis affiche la liste des étudiants déjà enregistrés.

**Utilisateur → Site Web (Flask) → Web3 (Web3.py) → Smart Contract → Blockchain (Ganache)**

```
student_registry_app/
├── contracts/StudentRegistry.sol   Smart contract Solidity (compilé dans Remix IDE)
├── artifacts/StudentRegistry.json  ABI + bytecode exportés de Remix
├── blockchain.py                   Couche Web3 : appels au contrat avec Web3.py
├── app.py                          Serveur Web Flask (page + API JSON)
├── templates/index.html            Formulaire + liste des étudiants
├── static/style.css, static/app.js Interface (HTML, CSS, JavaScript)
├── deploy.py                       Déploiement alternatif avec Web3.py
├── test_app.py                     Tests d'intégration (API → Web3.py → contrat)
└── START_STUDENT_APP.bat           Lancement en double-clic
```

## 1. Smart contract

`contracts/StudentRegistry.sol` stocke un tableau `Student { nom, prenom }` :

| Fonction | Rôle | Type |
|---|---|---|
| `addStudent(nom, prenom)` | Enregistre un étudiant (nom et prénom obligatoires) | transaction (écriture) |
| `getStudents()` | Retourne la liste complète | lecture (`view`, gratuite) |
| `getStudentCount()` | Retourne le nombre d'étudiants | lecture (`view`) |

Chaque ajout émet l'événement `StudentAdded(id, nom, prenom, addedBy)`.

### Compilation et déploiement avec Remix IDE

1. Lancer **Ganache** et cliquer sur **Quickstart** (RPC `http://127.0.0.1:7545`).
2. Ouvrir [Remix IDE](https://remix.ethereum.org) (ou Remix Desktop), créer le fichier
   `StudentRegistry.sol` et coller le contenu de `contracts/StudentRegistry.sol`.
3. Onglet **Solidity Compiler** : version `0.8.24`, puis **Advanced Configurations →
   EVM version : `paris`** (Ganache GUI ne supporte pas l'opcode `PUSH0` des versions
   plus récentes), puis **Compile**.
4. Onglet **Deploy & Run Transactions** : Environment → **Custom - External Http Provider**
   (ou **Dev - Ganache Provider**), URL `http://127.0.0.1:7545`, puis **Deploy**.
   Dans Chrome, autoriser l'accès au réseau local si le navigateur le demande.
5. Copier l'adresse affichée sous **Deployed Contracts** dans `.env` (`CONTRACT_ADDRESS=0x...`).

L'ABI utilisée par l'application est dans `artifacts/StudentRegistry.json`. Si le contrat
est modifié, recompiler dans Remix et recopier l'ABI (bouton **ABI** de l'onglet Solidity
Compiler) et le bytecode dans ce fichier.

**Alternative** : `python deploy.py` déploie le bytecode compilé par Remix avec Web3.py et
écrit l'adresse dans `artifacts/deployment.json` (utilisée si `CONTRACT_ADDRESS` est vide).
Pratique pour redéployer après un redémarrage de Ganache.

## 2. Application Web

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python app.py
```

Ouvrir **http://127.0.0.1:5000** (ou double-cliquer `START_STUDENT_APP.bat`).

- Formulaire **Nom / Prénom** → bouton **Enregistrer sur la blockchain** : envoie une
  transaction `addStudent` et affiche son hash et son numéro de bloc.
- Tableau **Étudiants enregistrés** : relu directement dans le contrat (`getStudents()`).
- Barre d'état : chaîne, dernier bloc, adresse du contrat, compte utilisé.

## 3. Connexion Web2 ↔ Web3 (Web3.py)

`blockchain.py` fait le lien entre Flask et la blockchain :

- **Lecture** : `contract.functions.getStudents().call()`, exécutée par le nœud, sans
  transaction ni gas.
- **Écriture** : `contract.functions.addStudent(nom, prenom).transact({"from": compte})`,
  puis `wait_for_transaction_receipt` attend l'inclusion dans un bloc.
- Avec Ganache, les comptes du nœud sont déverrouillés ; pour un réseau de test public,
  renseigner `PRIVATE_KEY` dans `.env` et la transaction est signée localement.

| Méthode | URL | Rôle |
|---|---|---|
| GET | `/api/config` | ABI du contrat et configuration réseaux (Ganache & Polygon Amoy) |
| GET | `/api/status` | Connexion, chaîne, bloc, contrat, compte |
| GET | `/api/students` | Liste des étudiants (`getStudents`) |
| POST | `/api/students` | Ajoute `{"nom", "prenom"}` (`addStudent`) |

Le serveur écoute uniquement sur `127.0.0.1` et refuse les POST venant d'un autre site.

## 4. Mode MetaMask & Polygon Amoy Testnet

L'interface Web permet désormais de connecter **MetaMask** directement dans le navigateur (via `ethers.js`) tout en gardant le mode **Serveur / Ganache** par défaut :

1. Cliquer sur **Connecter MetaMask**, puis sur **Polygon Amoy (Testnet)** : l'application bascule automatiquement sur le réseau `Chain ID 80002` (ou propose de l'ajouter dans MetaMask si absent).
2. Déployer `contracts/StudentRegistry.sol` dans Remix avec **Injected Provider - MetaMask** sur Polygon Amoy (avec des **POL** de test issus d'un faucet).
3. Coller l'adresse du contrat déployé dans le champ **Adresse du contrat** de l'interface Web (ou dans `.env` via `POLYGON_CONTRACT_ADDRESS=0x...`).
4. Enregistrer un étudiant : MetaMask demande la signature de la transaction et affiche ensuite un lien vers **PolygonScan Amoy**.

## 5. Automatisation GitHub Actions (CI/CD)

Le workflow `.github/workflows/student-registry-cicd.yml` automatise :
- **CI (`ci`)** sur chaque `push` / `pull_request` : démarre un nœud local **Anvil**, déploie `StudentRegistry` et exécute `python -m unittest test_app -v`.
- **CD (`deploy`)** via `workflow_dispatch` (après succès du CI) : déploie le contrat sur **Polygon Amoy** ou **Sepolia** avec `python deploy.py` en utilisant les secrets GitHub `RPC_URL` et `PRIVATE_KEY`, puis sauvegarde `artifacts/deployment.json` en artefact.

## Tests

Avec Ganache (ou `npx hardhat node`) lancé et `RPC_URL` réglé dans `.env` :

```bash
.venv\Scripts\python -m unittest test_app -v
```

Les tests déploient une instance neuve du contrat : la liste de l'application n'est pas modifiée.
