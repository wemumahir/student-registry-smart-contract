"""Tests d'integration : API Flask -> Web3.py -> contrat StudentRegistry sur une blockchain locale.

Chaque execution deploie une instance neuve du contrat (bytecode Remix), donc la liste de
l'application n'est pas modifiee. Necessite Ganache ou un noeud Hardhat sur RPC_URL.

Usage :
    python -m unittest test_app -v
"""

import os
import unittest

from dotenv import load_dotenv
from web3 import Web3

import app as webapp
from blockchain import StudentRegistryClient, load_artifact

load_dotenv()
RPC_URL = os.getenv("RPC_URL", "http://127.0.0.1:7545")


class StudentRegistryApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        w3 = Web3(Web3.HTTPProvider(RPC_URL))
        if not w3.is_connected():
            raise unittest.SkipTest(f"Blockchain injoignable sur {RPC_URL}")
        artifact = load_artifact()
        factory = w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
        tx_hash = factory.constructor().transact({"from": w3.eth.accounts[0]})
        address = w3.eth.wait_for_transaction_receipt(tx_hash).contractAddress
        webapp._client = StudentRegistryClient(RPC_URL, address)
        cls.http = webapp.app.test_client()

    def test_status_reports_deployed_contract(self):
        status = self.http.get("/api/status").get_json()
        self.assertTrue(status["connected"])
        self.assertTrue(status["contract_deployed"])
        listed = self.http.get("/api/students").get_json()
        self.assertEqual(status["student_count"], len(listed))

    def test_add_then_list_students(self):
        res = self.http.post("/api/students", json={"nom": "Alaoui", "prenom": "Sara"})
        self.assertEqual(res.status_code, 201, res.get_json())
        self.assertTrue(res.get_json()["tx_hash"].startswith("0x"))
        self.http.post("/api/students", json={"nom": "  Benali ", "prenom": "Youssef"})

        students = self.http.get("/api/students").get_json()
        self.assertEqual(students[-2:], [
            {"id": len(students) - 1, "nom": "Alaoui", "prenom": "Sara"},
            {"id": len(students), "nom": "Benali", "prenom": "Youssef"},
        ])

    def test_empty_field_is_rejected(self):
        res = self.http.post("/api/students", json={"nom": "Alaoui", "prenom": "  "})
        self.assertEqual(res.status_code, 400)
        self.assertIn("prenom", res.get_json()["error"])

    def test_too_long_field_is_rejected(self):
        res = self.http.post("/api/students", json={"nom": "x" * 65, "prenom": "Sara"})
        self.assertEqual(res.status_code, 400)

    def test_cross_origin_post_is_refused(self):
        res = self.http.post("/api/students", json={"nom": "A", "prenom": "B"},
                             headers={"Origin": "https://evil.example"})
        self.assertEqual(res.status_code, 403)


class StudentRegistryConfigTest(unittest.TestCase):
    def test_config_exposes_abi_and_polygon_amoy(self):
        client = webapp.app.test_client()
        res = client.get("/api/config")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIsInstance(data["abi"], list)
        self.assertTrue(any(item.get("name") == "addStudent" for item in data["abi"]))
        amoy = data["networks"]["polygon_amoy"]
        self.assertEqual(amoy["chain_id"], 80002)
        self.assertEqual(amoy["chain_id_hex"], "0x13882")


if __name__ == "__main__":
    unittest.main()
