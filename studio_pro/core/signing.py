# -*- coding: utf-8 -*-
"""Подписи Ed25519 для плагинов: автор подписывает (имя, версия, sha256), клиент проверяет."""
import base64
import hashlib

API_VERSION = 1


class SignatureError(Exception):
    pass


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def plugin_message(name: str, version: str, sha256: str) -> bytes:
    return f"{name}\n{version}\n{sha256}".encode("utf-8")


def _b64(s: str) -> bytes:
    try:
        return base64.b64decode(s, validate=True)
    except (ValueError, TypeError) as e:
        raise SignatureError("некорректная base64-строка") from e


def verify(pubkey_b64: str, message: bytes, signature_b64: str) -> bool:
    """True, если подпись верна. Импорт cryptography здесь, чтобы программа работала и без него."""
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as e:
        raise SignatureError("для проверки подписей нужен пакет cryptography") from e
    key_bytes = _b64(pubkey_b64)
    if len(key_bytes) != 32:
        return False
    try:
        Ed25519PublicKey.from_public_bytes(key_bytes).verify(_b64(signature_b64), message)
        return True
    except (InvalidSignature, SignatureError, ValueError):
        return False
