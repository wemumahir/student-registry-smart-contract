"""Couche Web3 : connexion a la blockchain et appels au smart contract (Web3.py).

C'est le pont entre l'application Web (Web2) et la blockchain (Web3) :
    Site Web (Flask) -> StudentRegistryClient (Web3.py) -> StudentRegistry -> Blockchain
"""

import json
from pathlib import Path

from web3 import Web3
from web3.exceptions import ContractLogicError

BASE_DIR = Path(__file__).resolve().parent
# ABI + bytecode exportes depuis Remix IDE (artifacts/StudentRegistry.json)
ARTIFACT_PATH = BASE_DIR / "artifacts" / "StudentRegistry.json"
# Adresse ecrite par deploy.py (utilisee si CONTRACT_ADDRESS n'est pas dans .env)
DEPLOYMENT_PATH = BASE_DIR / "artifacts" / "deployment.json"

MAX_FIELD_LENGTH = 64


class RegistryError(Exception):
    """Erreur metier renvoyee a l'utilisateur (saisie invalide, transaction refusee...)."""


def load_artifact() -> dict:
    return json.loads(ARTIFACT_PATH.read_text(encoding="utf-8"))


def resolve_contract_address(configured: str | None) -> str:
    if configured:
        return configured
    if DEPLOYMENT_PATH.exists():
        return json.loads(DEPLOYMENT_PATH.read_text(encoding="utf-8"))["address"]
    raise RegistryError(
        "Adresse du contrat inconnue : renseigner CONTRACT_ADDRESS dans .env "
        "(adresse affichee par Remix apres le deploiement)."
    )


def clean_field(value, label: str) -> str:
    text = (value or "").strip()
    if not text:
        raise RegistryError(f"Le champ {label} est obligatoire.")
    if len(text) > MAX_FIELD_LENGTH:
        raise RegistryError(f"Le champ {label} depasse {MAX_FIELD_LENGTH} caracteres.")
    return text


class StudentRegistryClient:
    def __init__(self, rpc_url: str, contract_address: str, private_key: str | None = None,
                 account_index: int = 0):
        self.rpc_url = rpc_url
        self.w3 = Web3(Web3.HTTPProvider(rpc_url, request_kwargs={"timeout": 10}))
        self.contract = self.w3.eth.contract(
            address=Web3.to_checksum_address(contract_address),
            abi=load_artifact()["abi"],
        )
        # Compte local (cle privee, ex: testnet) ou compte deverrouille du noeud (Ganache / Hardhat)
        self._local_account = self.w3.eth.account.from_key(private_key) if private_key else None
        self._account_index = account_index

    @property
    def sender(self) -> str:
        if self._local_account:
            return self._local_account.address
        return self.w3.eth.accounts[self._account_index]

    def status(self) -> dict:
        if not self.w3.is_connected():
            return {"connected": False, "rpc_url": self.rpc_url}
        deployed = len(self.w3.eth.get_code(self.contract.address)) > 0
        return {
            "connected": True,
            "rpc_url": self.rpc_url,
            "chain_id": self.w3.eth.chain_id,
            "block_number": self.w3.eth.block_number,
            "contract_address": self.contract.address,
            "contract_deployed": deployed,
            "account": self.sender,
            "student_count": self.contract.functions.getStudentCount().call() if deployed else 0,
        }

    def get_students(self) -> list[dict]:
        """Lecture (call, gratuite) de la liste complete stockee dans le contrat."""
        rows = self.contract.functions.getStudents().call()
        return [{"id": i + 1, "nom": nom, "prenom": prenom} for i, (nom, prenom) in enumerate(rows)]

    def add_student(self, nom, prenom) -> dict:
        """Ecriture (transaction) : enregistre un etudiant sur la blockchain."""
        nom = clean_field(nom, "nom")
        prenom = clean_field(prenom, "prenom")
        call = self.contract.functions.addStudent(nom, prenom)
        try:
            if self._local_account:
                tx = call.build_transaction({
                    "from": self.sender,
                    "nonce": self.w3.eth.get_transaction_count(self.sender),
                })
                signed = self._local_account.sign_transaction(tx)
                tx_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
            else:
                tx_hash = call.transact({"from": self.sender})
        except ContractLogicError as exc:
            raise RegistryError(f"Transaction refusee par le contrat : {exc}") from exc

        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=60)
        if receipt.status != 1:
            raise RegistryError("La transaction a echoue (status 0).")
        return {
            "nom": nom,
            "prenom": prenom,
            "tx_hash": tx_hash.to_0x_hex(),
            "block_number": receipt.blockNumber,
            "gas_used": receipt.gasUsed,
            "from": self.sender,
        }
