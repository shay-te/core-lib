"""CacheHandlerMemcached.delete_by_prefix against a real memcached: it lists the keys with `lru_crawler metadump`,
URL-decodes them, removes exactly the ones starting with the prefix, and waits out a crawler another request holds.
Skipped unless CORE_LIB_TEST_MEMCACHED_URL names a THROWAWAY memcached: every test flushes it."""
import os
import threading
import unittest

from core_lib.cache.cache_handler_memcached import CacheHandlerMemcached

MEMCACHED_URL = os.environ.get('CORE_LIB_TEST_MEMCACHED_URL')
FAMILY_PREFIX = 'acme_widget_list_1_'
MANY_KEYS_COUNT = 10_000
CONCURRENT_DELETES = 4


@unittest.skipUnless(MEMCACHED_URL, 'set CORE_LIB_TEST_MEMCACHED_URL to a throwaway memcached, e.g. 127.0.0.1:51211')
class TestCacheHandlerMemcachedDeleteByPrefix(unittest.TestCase):

    def setUp(self):
        self.cache_handler = CacheHandlerMemcached(MEMCACHED_URL)
        self.cache_handler.flush_all()
        self.addCleanup(self.cache_handler.flush_all)

    def test_removes_every_key_starting_with_the_prefix_and_keeps_the_rest(self):
        for key in ('acme_widget_list_1_1', 'acme_widget_list_1_2', 'acme_widget_list_1_', 'acme_widget_list_10_1',
                    'acme_widget_list_1', 'other_acme_widget_list_1_1'):
            self.cache_handler.set(key, {'key': key}, None)

        self.cache_handler.delete_by_prefix(FAMILY_PREFIX)

        self.assertIsNone(self.cache_handler.get('acme_widget_list_1_1'))
        self.assertIsNone(self.cache_handler.get('acme_widget_list_1_2'))
        self.assertIsNone(self.cache_handler.get('acme_widget_list_1_'))
        self.assertEqual({'key': 'acme_widget_list_10_1'}, self.cache_handler.get('acme_widget_list_10_1'))
        self.assertEqual({'key': 'acme_widget_list_1'}, self.cache_handler.get('acme_widget_list_1'))
        self.assertEqual({'key': 'other_acme_widget_list_1_1'}, self.cache_handler.get('other_acme_widget_list_1_1'))

    def test_a_key_the_dump_url_encodes_is_matched_by_its_real_name(self):
        # memcached URI-encodes keys in the dump: `%` and `!` (the empty-parameter marker) come back escaped
        self.cache_handler.set('acme_100%_1', 'percent', None)
        self.cache_handler.set('acme_widget_list_!Eproject_idE!_1', 'empty', None)
        self.cache_handler.set('acme_100_1', 'plain', None)

        self.cache_handler.delete_by_prefix('acme_100%_')
        self.cache_handler.delete_by_prefix('acme_widget_list_!Eproject_idE!_')

        self.assertIsNone(self.cache_handler.get('acme_100%_1'))
        self.assertIsNone(self.cache_handler.get('acme_widget_list_!Eproject_idE!_1'))
        self.assertEqual('plain', self.cache_handler.get('acme_100_1'))

    def test_with_no_matching_key_keeps_everything(self):
        self.cache_handler.set('acme_widget_1', 'one', None)

        self.cache_handler.delete_by_prefix('acme_gadget_')

        self.assertEqual('one', self.cache_handler.get('acme_widget_1'))

    def test_on_an_empty_cache_does_nothing(self):
        self.cache_handler.delete_by_prefix(FAMILY_PREFIX)

        self.assertIsNone(self.cache_handler.get('acme_widget_list_1_1'))

    def test_removes_a_large_family_and_keeps_the_rest(self):
        for i in range(MANY_KEYS_COUNT):
            self.cache_handler.set(f'{FAMILY_PREFIX}{i + 1}', i, None)
        self.cache_handler.set('acme_widget_1', 'kept', None)

        self.cache_handler.delete_by_prefix(FAMILY_PREFIX)

        for i in range(MANY_KEYS_COUNT):
            self.assertIsNone(self.cache_handler.get(f'{FAMILY_PREFIX}{i + 1}'))
        self.assertEqual('kept', self.cache_handler.get('acme_widget_1'))

    def test_concurrent_prefix_deletes_wait_for_the_crawler_and_all_finish(self):
        for family in range(CONCURRENT_DELETES):
            for i in range(MANY_KEYS_COUNT // CONCURRENT_DELETES):
                self.cache_handler.set(f'acme_family_{family + 1}_{i + 1}', i, None)
        errors = []

        def delete_family(family_prefix: str):
            try:
                CacheHandlerMemcached(MEMCACHED_URL).delete_by_prefix(family_prefix)
            except BaseException as error:
                errors.append(error)

        threads = [threading.Thread(target=delete_family, args=(f'acme_family_{family + 1}_',))
                   for family in range(CONCURRENT_DELETES)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual([], errors)
        for family in range(CONCURRENT_DELETES):
            for i in range(MANY_KEYS_COUNT // CONCURRENT_DELETES):
                self.assertIsNone(self.cache_handler.get(f'acme_family_{family + 1}_{i + 1}'))
