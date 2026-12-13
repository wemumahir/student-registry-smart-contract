"""Deploiement alternatif du contrat avec Web3.py.

Le contrat est compile dans Remix IDE ; artifacts/StudentRegistry.json contient l'ABI et le
bytecode exportes de Remix. Ce script deploie ce bytecode sur la blockchain configuree
(RPC_URL) et ecrit l'adresse dans artifacts/deployment.json, lue ensuite par app.py.

A utiliser si le deploiement depuis Remix n'est pas possible, ou pour redeployer
rapidement apres un redemarrage de Ganache.

Usage :
    python deploy.py
"""

import json
import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from web3 import Web3

from blockchain import DEPLOYMENT_PATH, load_artifact

load_dotenv()


def main():
    rpc_url = os.getenv("RPC_URL", "http://127.0.0.1:7545")
    w3 = Web3(Web3.HTTPProvider(rpc_url))
    if not w3.is_connected():
        raise SystemExit(f"[!] Blockchain injoignable sur {rpc_url}")

    artifact = load_artifact()
    factory = w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])

    private_key = os.getenv("PRIVATE_KEY")
    if private_key:
        account = w3.eth.account.from_key(private_key)
        tx = factory.constructor().build_transaction({
            "from": account.address,
            "nonce": w3.eth.get_transaction_count(account.address),
        })
        tx_hash = w3.eth.send_raw_transaction(account.sign_transaction(tx).raw_transaction)
        deployer = account.address
    else:
        deployer = w3.eth.accounts[int(os.getenv("ACCOUNT_INDEX", "0"))]
        tx_hash = factory.constructor().transact({"from": deployer})

    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
    deployment = {
        "address": receipt.contractAddress,
        "tx_hash": tx_hash.to_0x_hex(),
        "block_number": receipt.blockNumber,
        "deployer": deployer,
        "chain_id": w3.eth.chain_id,
        "rpc_url": rpc_url,
        "deployed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    DEPLOYMENT_PATH.write_text(json.dumps(deployment, indent=2), encoding="utf-8")

    print(f"[+] StudentRegistry deploye a l'adresse : {receipt.contractAddress}")
    print(f"[+] Transaction : {deployment['tx_hash']} (bloc {receipt.blockNumber})")
    print(f"[+] Adresse enregistree dans {DEPLOYMENT_PATH.name}")


if __name__ == "__main__":
    main()
