"""CacheHandler.delete_by_prefix removes exactly the values whose key starts with the prefix: on the RAM handler,
as a no-op on the no-cache handler, and as an abstract method no handler can leave out."""
import unittest
from datetime import timedelta

from core_lib.cache.cache_handler import CacheHandler
from core_lib.cache.cache_handler_no_cache import CacheHandlerNoCache
from core_lib.cache.cache_handler_ram import CacheHandlerRam

FAMILY_PREFIX = 'acme_widget_list_1_'


class _HandlerWithoutPrefixDelete(CacheHandler):

    def get(self, key):
        pass

    def set(self, key: str, value, expire: timedelta):
        pass

    def delete(self, key: str):
        pass

    def flush_all(self):
        pass


class TestCacheHandlerDeleteByPrefix(unittest.TestCase):

    def setUp(self):
        self.cache_handler = CacheHandlerRam()
        for key in ('acme_widget_list_1_1', 'acme_widget_list_1_2', 'acme_widget_list_1_', 'acme_widget_list_10_1',
                    'acme_widget_list_1', 'acme_widget_1', 'other_acme_widget_list_1_1'):
            self.cache_handler.set(key, {'key': key}, None)

    def test_ram_removes_every_key_starting_with_the_prefix_and_keeps_the_rest(self):
        self.cache_handler.delete_by_prefix(FAMILY_PREFIX)

        self.assertIsNone(self.cache_handler.get('acme_widget_list_1_1'))
        self.assertIsNone(self.cache_handler.get('acme_widget_list_1_2'))
        self.assertIsNone(self.cache_handler.get('acme_widget_list_1_'))
        self.assertEqual({'key': 'acme_widget_list_10_1'}, self.cache_handler.get('acme_widget_list_10_1'))
        self.assertEqual({'key': 'acme_widget_list_1'}, self.cache_handler.get('acme_widget_list_1'))
        self.assertEqual({'key': 'acme_widget_1'}, self.cache_handler.get('acme_widget_1'))
        self.assertEqual({'key': 'other_acme_widget_list_1_1'}, self.cache_handler.get('other_acme_widget_list_1_1'))

    def test_ram_with_no_matching_key_keeps_everything(self):
        self.cache_handler.delete_by_prefix('acme_gadget_')

        self.assertEqual(7, len(self.cache_handler.cached_function_responses))

    def test_ram_matches_case_sensitively(self):
        self.cache_handler.delete_by_prefix(FAMILY_PREFIX.upper())

        self.assertEqual({'key': 'acme_widget_list_1_1'}, self.cache_handler.get('acme_widget_list_1_1'))

    def test_ram_removes_an_expired_value_too(self):
        self.cache_handler.set('acme_widget_list_1_3', ['stale'], timedelta(seconds=-1))

        self.cache_handler.delete_by_prefix(FAMILY_PREFIX)

        self.assertNotIn('acme_widget_list_1_3', self.cache_handler.cached_function_responses)

    def test_ram_on_an_empty_cache_does_nothing(self):
        empty_cache_handler = CacheHandlerRam()

        empty_cache_handler.delete_by_prefix(FAMILY_PREFIX)

        self.assertEqual({}, empty_cache_handler.cached_function_responses)

    def test_ram_with_an_empty_prefix_removes_everything(self):
        self.cache_handler.delete_by_prefix('')

        self.assertEqual({}, self.cache_handler.cached_function_responses)

    def test_no_cache_handler_accepts_a_prefix_delete(self):
        no_cache_handler = CacheHandlerNoCache()

        no_cache_handler.delete_by_prefix(FAMILY_PREFIX)

        self.assertIsNone(no_cache_handler.get('acme_widget_list_1_1'))

    def test_a_handler_without_delete_by_prefix_cannot_be_built(self):
        with self.assertRaises(TypeError):
            _HandlerWithoutPrefixDelete()
