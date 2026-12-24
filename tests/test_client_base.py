import unittest

import requests

from core_lib.client.client_base import ClientBase

BASE_URL = 'https://api.example.com/v1'
TIMEOUT_SECONDS = 15


class RecordingSession(requests.Session):
    """The HTTP boundary: every `ClientBase` verb ends in `request`, recorded here and never sent."""

    def __init__(self):
        super().__init__()
        self.requests = []

    def request(self, method, url, **kwargs):
        self.requests.append((method, url, kwargs))
        return requests.Response()


class TestClientBase(unittest.TestCase):
    def setUp(self):
        self.session = RecordingSession()
        self.client = ClientBase(BASE_URL)
        self.client.session = self.session
        self.client.set_timeout(TIMEOUT_SECONDS)

    def test_patch_sends_only_the_given_body_to_the_joined_url(self):
        self.client._patch('/users/1', params={'notify': 'all'}, json={'name': 'Jon'})
        self.assertEqual(1, len(self.session.requests))
        method, url, kwargs = self.session.requests[0]
        self.assertEqual(('PATCH', f'{BASE_URL}/users/1'), (method, url))
        self.assertEqual({'name': 'Jon'}, kwargs['json'])
        self.assertEqual({'notify': 'all'}, kwargs['params'])
        self.assertEqual(TIMEOUT_SECONDS, kwargs['timeout'])

    def test_patch_carries_the_clients_headers_and_auth(self):
        self.client.set_headers({'X-Client': 'acme'})
        self.client.set_auth(('user', 'pass'))
        self.client._patch('users/1', headers={'X-Request': '7'})
        _, _, kwargs = self.session.requests[0]
        self.assertEqual({'X-Client': 'acme', 'X-Request': '7'}, kwargs['headers'])
        self.assertEqual(('user', 'pass'), kwargs['auth'])


if __name__ == '__main__':
    unittest.main()
