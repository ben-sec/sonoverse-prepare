"""Versiegeln von Track-Schlüsseln für die Zentrale (Verfahren X25519-HKDF-A256GCM).

Der Künstler kennt nur den öffentlichen X25519-Schlüssel der Zentrale. Für jeden Track-Schlüssel
wird ein Einmal-Schlüsselpaar erzeugt; daraus und aus dem Schlüssel der Zentrale entsteht per
HKDF-SHA256 ein AES-256-GCM-Schlüssel, der den 16-Byte-Track-Schlüssel verschlüsselt. Die
Stream-Kennung ist als Zusatzdaten (AAD) gebunden, ein versiegelter Schlüssel passt also nur
zu genau diesem Track. Öffnen kann ihn nur die Zentrale (zentrale/katalog/zugang.py: entsiegeln).
"""
from __future__ import annotations

import base64
import os

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

VERFAHREN = "X25519-HKDF-A256GCM"


def b64(daten: bytes) -> str:
    return base64.urlsafe_b64encode(daten).rstrip(b"=").decode()


def b64d(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def versiegeln(schluessel: bytes, jwk: dict, aad: str) -> dict:
    if jwk.get("kty") != "OKP" or jwk.get("crv") != "X25519":
        raise ValueError("Kein X25519-Schlüssel der Zentrale")
    empfaenger_roh = b64d(jwk["x"])
    empfaenger = X25519PublicKey.from_public_bytes(empfaenger_roh)
    einmal = X25519PrivateKey.generate()
    epk = einmal.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    kek = HKDF(hashes.SHA256(), 32, salt=epk + empfaenger_roh,
               info=b"marktplatz-hls-key-v1").derive(einmal.exchange(empfaenger))
    nonce = os.urandom(12)
    return {"alg": VERFAHREN, "kid": jwk["kid"], "epk": b64(epk), "nonce": b64(nonce),
            "ct": b64(AESGCM(kek).encrypt(nonce, schluessel, aad.encode()))}
