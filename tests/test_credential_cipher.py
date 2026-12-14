"""CredentialCipher: Fernet round-trip, tamper and expiry rejection, key never echoed."""
import json
import time
import unittest

from cryptography.fernet import Fernet, InvalidToken

from core_lib.helpers.credential_cipher import CredentialCipher

SECRET = {'refresh_token': 'acme-refresh-secret', 'nested': {'n': 1}}


class TestCredentialCipher(unittest.TestCase):
    def setUp(self):
        self.encryption_key = Fernet.generate_key().decode('utf-8')
        self.credential_cipher = CredentialCipher(self.encryption_key)

    def test_round_trip_returns_the_same_dict(self):
        self.assertEqual(SECRET, self.credential_cipher.decrypt(self.credential_cipher.encrypt(SECRET)))

    def test_ciphertext_does_not_contain_the_plaintext_and_differs_per_call(self):
        first = self.credential_cipher.encrypt(SECRET)
        second = self.credential_cipher.encrypt(SECRET)
        self.assertNotIn('acme-refresh-secret', first)
        self.assertNotEqual(first, second)
        self.assertEqual(SECRET, json.loads(Fernet(self.encryption_key).decrypt(first.encode('utf-8'))))

    def test_another_key_cannot_decrypt(self):
        token = CredentialCipher(Fernet.generate_key().decode('utf-8')).encrypt(SECRET)
        with self.assertRaises(InvalidToken):
            self.credential_cipher.decrypt(token)

    def test_tampered_forged_or_empty_tokens_are_rejected(self):
        token = self.credential_cipher.encrypt(SECRET)
        for bad_token in [token[:-4] + 'AAAA' if not token.endswith('AAAA') else token[:-4] + 'BBBB', '', 'not-a-token']:
            with self.subTest(bad_token=bad_token):
                with self.assertRaises(InvalidToken):
                    self.credential_cipher.decrypt(bad_token)

    def test_ttl_rejects_old_tokens_only_when_asked(self):
        old_token = Fernet(self.encryption_key).encrypt_at_time(b'{"a": 1}', int(time.time()) - 120).decode('utf-8')
        with self.assertRaises(InvalidToken):
            self.credential_cipher.decrypt(old_token, ttl_seconds=60)
        self.assertEqual({'a': 1}, self.credential_cipher.decrypt(old_token, ttl_seconds=600))
        self.assertEqual({'a': 1}, self.credential_cipher.decrypt(old_token))

    def test_a_malformed_key_is_refused_without_echoing_it(self):
        for encryption_key in ['', 'too-short', 'x' * 44]:
            with self.subTest(encryption_key=encryption_key):
                with self.assertRaises(ValueError) as context:
                    CredentialCipher(encryption_key)
                if encryption_key:
                    self.assertNotIn(encryption_key, str(context.exception))


if __name__ == '__main__':
    unittest.main()
