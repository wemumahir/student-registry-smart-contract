"""Application Web (Flask) : formulaire d'ajout et liste des etudiants enregistres sur la blockchain.

Flux : Utilisateur -> Site Web -> Web3 (Web3.py) -> Smart Contract -> Blockchain

Usage :
    python app.py            puis ouvrir http://127.0.0.1:5000
"""

import os
from urllib.parse import urlsplit

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from requests.exceptions import RequestException

from blockchain import RegistryError, StudentRegistryClient, load_artifact, resolve_contract_address

load_dotenv()

RPC_URL = os.getenv("RPC_URL", "http://127.0.0.1:7545")
POLYGON_AMOY_RPC = os.getenv("POLYGON_AMOY_RPC", "https://rpc-amoy.polygon.technology")
PORT = int(os.getenv("PORT", "5000"))

app = Flask(__name__)
_client = None


def _optional_contract_address(env_var: str = "CONTRACT_ADDRESS") -> str | None:
    configured = os.getenv(env_var)
    if configured:
        return configured
    if env_var == "CONTRACT_ADDRESS":
        try:
            return resolve_contract_address(None)
        except RegistryError:
            return None
    return None


def get_client() -> StudentRegistryClient:
    global _client
    if _client is None:
        _client = StudentRegistryClient(
            rpc_url=RPC_URL,
            contract_address=resolve_contract_address(os.getenv("CONTRACT_ADDRESS")),
            private_key=os.getenv("PRIVATE_KEY") or None,
            account_index=int(os.getenv("ACCOUNT_INDEX", "0")),
        )
    return _client


@app.errorhandler(RegistryError)
def registry_error(exc):
    return jsonify({"error": str(exc)}), 400


@app.errorhandler(RequestException)
def rpc_error(exc):
    return jsonify({"error": f"Blockchain injoignable sur {RPC_URL} (Ganache est-il lance ?)"}), 503


@app.before_request
def same_origin_only():
    """Refuse les POST envoyes depuis un autre site (protection CSRF minimale)."""
    origin = request.headers.get("Origin")
    if request.method == "POST" and origin and urlsplit(origin).netloc != request.host:
        return jsonify({"error": "Origine interdite"}), 403


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/config")
def config():
    """Configuration Web3 pour le navigateur (ABI + réseaux supportés + adresses)."""
    artifact = load_artifact()
    default_addr = _optional_contract_address("CONTRACT_ADDRESS")
    amoy_addr = _optional_contract_address("POLYGON_CONTRACT_ADDRESS") or default_addr
    return jsonify({
        "abi": artifact["abi"],
        "contract_address": default_addr,
        "networks": {
            "ganache": {
                "chain_id": 1337,
                "chain_id_hex": "0x539",
                "name": "Ganache Local",
                "rpc_url": RPC_URL,
                "contract_address": default_addr or "",
            },
            "polygon_amoy": {
                "chain_id": 80002,
                "chain_id_hex": "0x13882",
                "name": "Polygon Amoy Testnet",
                "rpc_url": POLYGON_AMOY_RPC,
                "explorer_url": "https://amoy.polygonscan.com",
                "currency": {"name": "POL", "symbol": "POL", "decimals": 18},
                "contract_address": amoy_addr or "",
            },
        },
    })


@app.get("/api/status")
def status():
    return jsonify(get_client().status())


@app.get("/api/students")
def list_students():
    return jsonify(get_client().get_students())


@app.post("/api/students")
def add_student():
    data = request.get_json(silent=True) or {}
    result = get_client().add_student(data.get("nom"), data.get("prenom"))
    return jsonify(result), 201


if __name__ == "__main__":
    print(f"[+] Blockchain (RPC)  : {RPC_URL}")
    print(f"[+] Application Web   : http://127.0.0.1:{PORT}")
    app.run(host="127.0.0.1", port=PORT, debug=False)
