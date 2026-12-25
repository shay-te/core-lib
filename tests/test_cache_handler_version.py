"""CacheHandler's family versions on RAM, and on a real Redis and memcached when CORE_LIB_TEST_REDIS_URL /
CORE_LIB_TEST_MEMCACHED_URL name THROWAWAY servers (every case empties them): a family's prefix carries a random version
stored in the cache, and `bump` moves it to a new one and a thread deletes the previous version's keys. How
`@Cache` uses them: `test_cache_key_prefix.py`."""
import os
import subprocess
import sys
import unittest
from datetime import timedelta

from core_lib.cache.cache_handler import VERSION_KEY_SUFFIX, VERSION_LENGTH
from tests.test_data.test_utils import join_cache_cleanups, new_cache_handlers

# no separator after the id: the family of widget 1 is a prefix of the family of widget 17, which a bump keeps
FAMILY = 'acme_widget_1'
OTHER_FAMILY = 'acme_widget_17'
EXPIRE = timedelta(minutes=10)
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXIT_WAIT_SECONDS = 30
# an app that moves a family and ends while the cleanup of the previous version still has a minute to run
APP_ENDING_DURING_A_CLEANUP = '''
import time
from core_lib.cache.cache_handler_ram import CacheHandlerRam


class SlowCleanupCacheHandler(CacheHandlerRam):
    def delete_by_prefix(self, prefix):
        time.sleep(60)


cache_handler = SlowCleanupCacheHandler()
cache_handler.family_prefix('acme_widget_1')
cache_handler.bump('acme_widget_1')
'''


class TestCacheHandlerVersion(unittest.TestCase):

    def setUp(self):
        self.cache_handlers = new_cache_handlers(self)

    def test_a_new_family_gets_a_stored_version_and_keeps_its_prefix(self):
        for cache_handler in self.cache_handlers:
            with self.subTest(type(cache_handler).__name__):
                family_prefix = cache_handler.family_prefix(FAMILY)

                version = cache_handler.get(FAMILY + VERSION_KEY_SUFFIX)
                self.assertEqual(VERSION_LENGTH, len(version))
                int(version, 16)  # hex digits only
                self.assertEqual(FAMILY + version, family_prefix)
                self.assertEqual(family_prefix, cache_handler.family_prefix(FAMILY))

    def test_bump_moves_to_a_new_version_and_deletes_only_the_previous_versions_keys(self):
        for cache_handler in self.cache_handlers:
            with self.subTest(type(cache_handler).__name__):
                previous_prefix = cache_handler.family_prefix(FAMILY)
                other_family_key = cache_handler.family_prefix(OTHER_FAMILY) + '1'
                cache_handler.set(previous_prefix + '1', 'page 1', EXPIRE)
                cache_handler.set(previous_prefix + '2', 'page 2', EXPIRE)
                cache_handler.set(other_family_key, 'other family', EXPIRE)

                cache_handler.bump(FAMILY)
                join_cache_cleanups()

                self.assertNotEqual(previous_prefix, cache_handler.family_prefix(FAMILY))
                self.assertIsNone(cache_handler.get(previous_prefix + '1'))
                self.assertIsNone(cache_handler.get(previous_prefix + '2'))
                self.assertEqual('other family', cache_handler.get(other_family_key))

    def test_a_bump_with_no_version_yet_stores_one_and_deletes_nothing(self):
        for cache_handler in self.cache_handlers:
            with self.subTest(type(cache_handler).__name__):
                # a family named after the missing version must not be taken for that family's keys
                none_family_key = f'{FAMILY}None1'
                cache_handler.set(none_family_key, 'kept', EXPIRE)

                cache_handler.bump(FAMILY)
                join_cache_cleanups()

                self.assertEqual(VERSION_LENGTH, len(cache_handler.get(FAMILY + VERSION_KEY_SUFFIX)))
                self.assertEqual('kept', cache_handler.get(none_family_key))

    def test_an_app_that_ends_does_not_wait_for_a_running_cleanup(self):
        # `timeout` raises when the app is still running: the cleanup would hold it for a minute
        completed = subprocess.run([sys.executable, '-c', APP_ENDING_DURING_A_CLEANUP], cwd=REPO_ROOT,
                                   capture_output=True, text=True, timeout=EXIT_WAIT_SECONDS)

        self.assertEqual((0, ''), (completed.returncode, completed.stderr))
