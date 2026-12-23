import json

from cryptography.fernet import Fernet


class CredentialCipher(object):
    """Fernet encryption of JSON dicts, for a secret kept in a database column."""

    def __init__(self, encryption_key: str):
        self._fernet = Fernet(encryption_key)

    def encrypt(self, data: dict) -> str:
        return self._fernet.encrypt(json.dumps(data).encode()).decode()

    def decrypt(self, token: str, ttl_seconds: int = None) -> dict:
        """Raises `cryptography.fernet.InvalidToken` for a forged, tampered or expired token."""
        return json.loads(self._fernet.decrypt(token.encode(), ttl=ttl_seconds))
