"""IPFS / Pinata snapshot and Web3 smart-contract audit trail client."""

from __future__ import annotations

import hashlib
import json
import logging
import os
from typing import Any, Dict

import requests
from web3 import Web3

import config
from security_utils import mask_sensitive

logger = logging.getLogger("autovault.vault")

AUTOVAULT_ABI = """
[
    {
        "inputs": [],
        "name": "triggerEmergencyLockdown",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "inputs": [{"internalType": "string", "name": "_newCID", "type": "string"}],
        "name": "updateCleanCID",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "inputs": [],
        "name": "restoreSystem",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    }
]
"""


class BlockchainVault:
    """Manages directory snapshots (Demo / Pinata) and smart-contract lockdown records."""

    def __init__(self) -> None:
        self.demo_mode: bool = config.DEMO_MODE
        self.connected: bool = False
        self.latest_cid: str = ""
        self.latest_tx: str = ""
        self.block_number: int = 0
        self.w3 = None
        self.contract = None

        if not self.demo_mode:
            try:
                self.w3 = Web3(Web3.HTTPProvider(config.RPC_URL, request_kwargs={"timeout": 10}))
                self.connected = self.w3.is_connected()
                if self.connected and config.CONTRACT_ADDRESS:
                    self.block_number = self.w3.eth.block_number
                    self.contract = self.w3.eth.contract(
                        address=Web3.to_checksum_address(config.CONTRACT_ADDRESS),
                        abi=json.loads(AUTOVAULT_ABI),
                    )
            except Exception as exc:
                logger.warning("Blockchain RPC connection failed: %s", mask_sensitive(str(exc)))
                self.connected = False
        else:
            self.connected = True

    def take_snapshot(self, folder_path: str) -> str:
        """Compute snapshot digest in demo mode or pin JSON summary to Pinata in live mode."""
        h = hashlib.sha256()
        file_count = 0
        try:
            with os.scandir(folder_path) as entries:
                for entry in sorted(entries, key=lambda e: e.name):
                    if entry.is_file():
                        file_count += 1
                        with open(entry.path, "rb") as fh:
                            while chunk := fh.read(65536):
                                h.update(chunk)
        except OSError as exc:
            logger.warning("Snapshot directory read failed for %s: %s", folder_path, exc)

        digest = h.hexdigest()
        if self.demo_mode:
            cid = f"QmDemo{digest[:20]}"
            self.latest_cid = cid
            return cid

        if not config.PINATA_API_KEY or not config.PINATA_SECRET:
            logger.warning("Pinata credentials missing while DEMO_MODE=False")
            return "QmMissingPinataCreds"

        headers = {
            "pinata_api_key": config.PINATA_API_KEY,
            "pinata_secret_api_key": config.PINATA_SECRET,
        }
        try:
            response = requests.post(
                "https://api.pinata.cloud/pinning/pinJSONToIPFS",
                json={"snapshot_sha256": digest, "file_count": file_count},
                headers=headers,
                timeout=10,
            )
            if response.status_code == 200:
                cid = str(response.json().get("IpfsHash", ""))
                self.latest_cid = cid
                return cid
            logger.warning("Pinata upload returned HTTP %s", response.status_code)
        except requests.RequestException as exc:
            logger.warning("Pinata request error: %s", mask_sensitive(str(exc)))
        return "QmErrorCID"

    def trigger_lockdown_contract(self, cid: str) -> str:
        """Record emergency lockdown + clean CID on-chain (or mock TX in demo mode)."""
        if self.demo_mode:
            tx_hash = "0x" + os.urandom(32).hex()
            self.latest_tx = tx_hash
            self.block_number += 1
            return tx_hash

        if not self.connected or not self.contract or not config.PRIVATE_KEY:
            return "0xErrorTx"
        try:
            account = self.w3.eth.account.from_key(config.PRIVATE_KEY)
            nonce = self.w3.eth.get_transaction_count(account.address)
            tx1 = self.contract.functions.triggerEmergencyLockdown().build_transaction({
                "chainId": self.w3.eth.chain_id,
                "gas": 200000,
                "gasPrice": self.w3.eth.gas_price,
                "nonce": nonce,
            })
            signed_tx1 = self.w3.eth.account.sign_transaction(tx1, private_key=config.PRIVATE_KEY)
            raw1 = getattr(signed_tx1, "raw_transaction", getattr(signed_tx1, "rawTransaction", None))
            self.w3.eth.send_raw_transaction(raw1)

            nonce += 1
            tx2 = self.contract.functions.updateCleanCID(cid).build_transaction({
                "chainId": self.w3.eth.chain_id,
                "gas": 200000,
                "gasPrice": self.w3.eth.gas_price,
                "nonce": nonce,
            })
            signed_tx2 = self.w3.eth.account.sign_transaction(tx2, private_key=config.PRIVATE_KEY)
            raw2 = getattr(signed_tx2, "raw_transaction", getattr(signed_tx2, "rawTransaction", None))
            tx_hash2 = self.w3.eth.send_raw_transaction(raw2)

            self.latest_tx = self.w3.to_hex(tx_hash2)
            return self.latest_tx
        except Exception as exc:
            logger.error("Smart contract TX failed: %s", mask_sensitive(str(exc)))
            return "0xErrorTx"

    def get_status(self) -> Dict[str, Any]:
        return {
            "connected": self.connected,
            "latest_cid": self.latest_cid,
            "latest_tx": self.latest_tx,
            "block_number": self.block_number,
            "demo_mode": self.demo_mode,
        }
