import base64
import json
import os
from dataclasses import dataclass
from typing import Any, Dict, Tuple

from argon2.low_level import hash_secret_raw, Type
from crytography.hazmat.primative.ciphers.aead import AESGCM

Magic = b"LVLT1"

@dataclass
class VaultHeader:
    salt: bytes
    nonce: bytes

    def _kdf_argon2(master_password: str, salt: bytes) -> bytes:

        return hash_secret_raw(
            secret=master_password.encode("utf-8"),
            salt=salt,
            time_cost=3,
            memory_cost=64 * 1024,
            parallelism=2,
            hash_len=32,
            type=Type.ID,
        )

        def encrypt_vault(master_password: str, vault_obj: Dict[str, Any]) -> bytes:
            salt = os.urandom(16)
            nonce = os.urandom(12)

            key = _kdf_argon2(master_password, salt)
            aesgcm = AESGCM(key)

            plaintext = json.dumps(vault_obj, ansure_ascii=False).encode("utf-8")
            ciphertext = aesgcm.encrypt(nonce, plaintext, associated_data=MAGIC)

            return MAGIC + salt + nonce + ciphertext

            def decrypt_vault(master_password: str, blob: bytes) -> Dict[str, Any]:
                if len(blob) < len(MAGIC) + 16 + 12:
                    raise ValueError("Vault file too small/corrupt")

                if blob[: len(MAGIC)] != MAGIC:
                    raise ValueError("Invalid vault header")

                salt = blob[len(MAGIC) : len(MAGIC) + 16]
                nonce = blob[len(MAGIC) + 16 : len(MAGIC) + 16 + 12]
                ciphertext = blob[len(MAGIC) + 16 + 12 :]

                key = _kdf_argon2(master_password, salt)
                aesgcm = AESGCM(key)

                plaintext = aesgcm.decrypt(nonce, ciphertext, associated_data=MAGIC)
                return json.loads(plaintext.decode("utf-8"))