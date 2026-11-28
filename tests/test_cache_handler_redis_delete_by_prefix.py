"""CacheHandlerRedis.delete_by_prefix against a real Redis: it removes exactly the keys starting with the prefix, and
glob characters in the prefix match only themselves. Skipped unless CORE_LIB_TEST_REDIS_URL names a THROWAWAY Redis:
every test flushes it."""
import os
import unittest
from datetime import timedelta

from core_lib.cache.cache_handler_redis import CacheHandlerRedis

REDIS_URL = os.environ.get('CORE_LIB_TEST_REDIS_URL')
FAMILY_PREFIX = 'acme_widget_list_1_'
# More keys than one SCAN batch returns (10 by default), so the walk must page
MANY_KEYS_COUNT = 2500
# A real expiry: on master `set` turns `None` into `ex=-1`, which Redis refuses
EXPIRE = timedelta(minutes=10)


@unittest.skipUnless(REDIS_URL, 'set CORE_LIB_TEST_REDIS_URL to a throwaway Redis, e.g. redis://127.0.0.1:56379/0')
class TestCacheHandlerRedisDeleteByPrefix(unittest.TestCase):

    def setUp(self):
        self.cache_handler = CacheHandlerRedis(REDIS_URL)
        self.cache_handler.flush_all()
        self.addCleanup(self.cache_handler.flush_all)

    def test_removes_every_key_starting_with_the_prefix_and_keeps_the_rest(self):
        for key in ('acme_widget_list_1_1', 'acme_widget_list_1_2', 'acme_widget_list_1_', 'acme_widget_list_10_1',
                    'acme_widget_list_1', 'other_acme_widget_list_1_1'):
            self.cache_handler.set(key, {'key': key}, EXPIRE)

        self.cache_handler.delete_by_prefix(FAMILY_PREFIX)

        self.assertIsNone(self.cache_handler.get('acme_widget_list_1_1'))
        self.assertIsNone(self.cache_handler.get('acme_widget_list_1_2'))
        self.assertIsNone(self.cache_handler.get('acme_widget_list_1_'))
        self.assertEqual({'key': 'acme_widget_list_10_1'}, self.cache_handler.get('acme_widget_list_10_1'))
        self.assertEqual({'key': 'acme_widget_list_1'}, self.cache_handler.get('acme_widget_list_1'))
        self.assertEqual({'key': 'other_acme_widget_list_1_1'}, self.cache_handler.get('other_acme_widget_list_1_1'))

    def test_glob_characters_in_the_prefix_match_only_themselves(self):
        for key in ('acme_a*_1', 'acme_a?_1', 'acme_a[b]_1', 'acme_a\\_1', 'acme_ab_1', 'acme_a_1', 'acme_ab]_1'):
            self.cache_handler.set(key, key, EXPIRE)

        for prefix in ('acme_a*_', 'acme_a?_', 'acme_a[b]_', 'acme_a\\_'):
            self.cache_handler.delete_by_prefix(prefix)

        self.assertIsNone(self.cache_handler.get('acme_a*_1'))
        self.assertIsNone(self.cache_handler.get('acme_a?_1'))
        self.assertIsNone(self.cache_handler.get('acme_a[b]_1'))
        self.assertIsNone(self.cache_handler.get('acme_a\\_1'))
        self.assertEqual('acme_ab_1', self.cache_handler.get('acme_ab_1'))
        self.assertEqual('acme_a_1', self.cache_handler.get('acme_a_1'))
        self.assertEqual('acme_ab]_1', self.cache_handler.get('acme_ab]_1'))

    def test_with_no_matching_key_keeps_everything(self):
        self.cache_handler.set('acme_widget_1', 'one', EXPIRE)

        self.cache_handler.delete_by_prefix('acme_gadget_')

        self.assertEqual('one', self.cache_handler.get('acme_widget_1'))

    def test_removes_a_family_larger_than_one_scan_batch(self):
        for i in range(MANY_KEYS_COUNT):
            self.cache_handler.set(f'{FAMILY_PREFIX}{i + 1}', i, EXPIRE)
        self.cache_handler.set('acme_widget_1', 'kept', EXPIRE)

        self.cache_handler.delete_by_prefix(FAMILY_PREFIX)

        self.assertEqual([], list(self.cache_handler.redis_client.scan_iter(match=FAMILY_PREFIX + '*')))
        self.assertEqual('kept', self.cache_handler.get('acme_widget_1'))
