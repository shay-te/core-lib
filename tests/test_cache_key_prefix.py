"""A family of cached reads: each read names its family with `key_prefix`, and is stored after the family's version;
a write with `key_prefix` and `invalidate=True` moves the family to a new version, so the very next read misses,
and a thread deletes the previous version's keys. Only a successful call moves it, and inside a @Transaction() only
once it commits.

RAM always takes part. Redis and memcached join when `CORE_LIB_TEST_REDIS_URL` / `CORE_LIB_TEST_MEMCACHED_URL` name
THROWAWAY servers (every case empties them)."""
import itertools
import socket
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

import redis

from core_lib.cache.cache_decorator import Cache
from core_lib.cache.cache_handler import VERSION_KEY_SUFFIX, VERSION_LENGTH
from core_lib.cache.cache_handler_memcached import CacheHandlerMemcached
from core_lib.cache.cache_handler_redis import CacheHandlerRedis
from core_lib.connection.transaction_decorator import Transaction
from core_lib.core_lib import CoreLib
from tests.test_data.test_utils import SERVER_CACHE_HANDLER_CLASS_URLS, join_cache_cleanups, new_cache_handlers

FAMILY_TEST_CACHE = 'core_lib_test_key_prefix_cache'
CACHE_KEY_THING = 'acme_thing_{project_id}'  # one entry, outside the family
# The family's prefix ends with a separator, and every key of the family starts with it
CACHE_KEY_THING_LIST_PREFIX = 'acme_thing_list_{project_id}_'
CACHE_KEY_THING_LIST = CACHE_KEY_THING_LIST_PREFIX + '{page}'
CACHE_KEY_THING_SEARCH = CACHE_KEY_THING_LIST_PREFIX + 'search_{query}'
CACHE_KEY_THING_SLOW = CACHE_KEY_THING_LIST_PREFIX + 'slowly'
FAMILY_1 = 'acme_thing_list_1_'
OTHER_PROJECT_ID = 17  # its family starts like project 1's, but for the `_` ending the prefix
MAX_KEY_LENGTH = 250
LONG_PROJECT_ID = 'w' * 300
LONG_QUERY = 'q' * 300
PAGES = range(1, 4)
SLOW_READ_WAIT_SECONDS = 10

_calls = itertools.count(1)
_things = {}  # project id -> the value its lists show, as a database would hold it
_slow_read_started = threading.Event()
_slow_read_may_return = threading.Event()


@Cache(CACHE_KEY_THING_LIST, handler_name=FAMILY_TEST_CACHE, key_prefix=CACHE_KEY_THING_LIST_PREFIX)
def list_things(project_id: int, page: int) -> dict:
    return {'value': _things.get(project_id), 'page': page, 'call': next(_calls)}


@Cache(CACHE_KEY_THING_SEARCH, handler_name=FAMILY_TEST_CACHE, key_prefix=CACHE_KEY_THING_LIST_PREFIX)
def search_things(project_id: int, query: str) -> dict:
    return {'value': _things.get(project_id), 'call': next(_calls)}


@Cache(CACHE_KEY_THING_SLOW, handler_name=FAMILY_TEST_CACHE, key_prefix=CACHE_KEY_THING_LIST_PREFIX)
def read_things_slowly(project_id: int) -> dict:
    value = _things.get(project_id)
    _slow_read_started.set()
    _slow_read_may_return.wait(SLOW_READ_WAIT_SECONDS)
    return {'value': value, 'call': next(_calls)}


@Cache(key_prefix=CACHE_KEY_THING_LIST_PREFIX, handler_name=FAMILY_TEST_CACHE, invalidate=True)
def change_things(project_id: int, value: str) -> str:
    _things[project_id] = value
    return 'changed'


@Cache(key_prefix=CACHE_KEY_THING_LIST_PREFIX, handler_name=FAMILY_TEST_CACHE, invalidate=True)
def fail_to_change_things(project_id: int):
    raise RuntimeError('the change failed')


@Cache(CACHE_KEY_THING, handler_name=FAMILY_TEST_CACHE)
def get_thing(project_id: int) -> dict:
    return {'value': _things.get(project_id), 'call': next(_calls)}


@Cache(CACHE_KEY_THING, handler_name=FAMILY_TEST_CACHE, invalidate=True)
@Cache(key_prefix=CACHE_KEY_THING_LIST_PREFIX, handler_name=FAMILY_TEST_CACHE, invalidate=True)
def change_thing_and_things(project_id: int, value: str) -> str:
    _things[project_id] = value
    return 'changed'


def _unused_port() -> int:
    with socket.socket() as unused_port_socket:
        unused_port_socket.bind(('127.0.0.1', 0))
        return unused_port_socket.getsockname()[1]


def _use(cache_handler):
    CoreLib.cache_registry.unregister(FAMILY_TEST_CACHE)
    CoreLib.cache_registry.register(FAMILY_TEST_CACHE, cache_handler)


class TestCacheKeyPrefix(unittest.TestCase):

    @classmethod
    def tearDownClass(cls):
        CoreLib.cache_registry.unregister(FAMILY_TEST_CACHE)

    def setUp(self):
        _things.clear()
        self.cache_handlers = new_cache_handlers(self)

    def test_the_next_read_after_a_change_sees_it_on_every_page_without_waiting_for_the_cleanup(self):
        for cache_handler in self.cache_handlers:
            with self.subTest(type(cache_handler).__name__):
                _use(cache_handler)
                _things[1] = 'before'
                for page in PAGES:
                    self.assertEqual('before', list_things(1, page)['value'])

                self.assertEqual('changed', change_things(1, 'after'))

                for page in PAGES:  # no join: the cleanup may still be running
                    self.assertEqual('after', list_things(1, page)['value'])

    def test_a_failed_change_moves_nothing(self):
        for cache_handler in self.cache_handlers:
            with self.subTest(type(cache_handler).__name__):
                _use(cache_handler)
                page = list_things(1, 1)
                version = cache_handler.get(FAMILY_1 + VERSION_KEY_SUFFIX)

                with self.assertRaises(RuntimeError):
                    fail_to_change_things(1)

                self.assertEqual(version, cache_handler.get(FAMILY_1 + VERSION_KEY_SUFFIX))
                self.assertEqual(page, list_things(1, 1))

    def test_a_read_that_started_before_a_change_is_never_served_after_it(self):
        # the read takes the data, the change commits and moves the family on, and only then does the read store
        # what it took: with a delete instead of a version, that stale result would stay in the cache
        for cache_handler in self.cache_handlers:
            with self.subTest(type(cache_handler).__name__):
                _use(cache_handler)
                _slow_read_started.clear()
                _slow_read_may_return.clear()
                _things[1] = 'before'
                with ThreadPoolExecutor(max_workers=1) as executor:
                    slow_read = executor.submit(read_things_slowly, 1)
                    self.assertTrue(_slow_read_started.wait(SLOW_READ_WAIT_SECONDS))

                    change_things(1, 'after')
                    _slow_read_may_return.set()

                    self.assertEqual('before', slow_read.result()['value'])
                self.assertEqual('after', read_things_slowly(1)['value'])

    def test_inside_a_transaction_the_family_moves_only_after_the_commit(self):
        for cache_handler in self.cache_handlers:
            with self.subTest(type(cache_handler).__name__):
                _use(cache_handler)
                list_things(1, 1)
                version = cache_handler.get(FAMILY_1 + VERSION_KEY_SUFFIX)
                versions_inside = []

                @Transaction()
                def change():
                    change_things(1, 'after')
                    versions_inside.append(cache_handler.get(FAMILY_1 + VERSION_KEY_SUFFIX))

                change()

                self.assertEqual([version], versions_inside)
                self.assertEqual('after', list_things(1, 1)['value'])

    def test_a_rolled_back_transaction_moves_nothing(self):
        for cache_handler in self.cache_handlers:
            with self.subTest(type(cache_handler).__name__):
                _use(cache_handler)
                page = list_things(1, 1)

                @Transaction()
                def change_then_fail():
                    change_things(1, 'after')
                    raise RuntimeError('roll back')

                with self.assertRaises(RuntimeError):
                    change_then_fail()

                self.assertEqual(page, list_things(1, 1))

    def test_a_key_cut_at_its_maximum_length_keeps_its_version(self):
        for cache_handler in self.cache_handlers:
            with self.subTest(type(cache_handler).__name__):
                _use(cache_handler)
                found = search_things(1, LONG_QUERY)
                cut_key = (cache_handler.family_prefix(FAMILY_1) + 'search_' + LONG_QUERY)[:MAX_KEY_LENGTH]
                self.assertEqual(found, cache_handler.get(cut_key))

                change_things(1, 'after')

                self.assertEqual('after', search_things(1, LONG_QUERY)['value'])

    def test_a_family_longer_than_its_room_is_cut_before_its_version_and_still_moves(self):
        for cache_handler in self.cache_handlers:
            with self.subTest(type(cache_handler).__name__):
                _use(cache_handler)
                # the family is cut to leave room for the version, so the page is cut away and pages share one entry
                first_page = list_things(LONG_PROJECT_ID, 1)
                self.assertEqual(first_page, list_things(LONG_PROJECT_ID, 2))
                family = f'acme_thing_list_{LONG_PROJECT_ID}_'[: MAX_KEY_LENGTH - VERSION_LENGTH]
                self.assertEqual(first_page, cache_handler.get(cache_handler.family_prefix(family)))

                change_things(LONG_PROJECT_ID, 'after')

                self.assertEqual('after', list_things(LONG_PROJECT_ID, 1)['value'])

    def test_a_lost_version_makes_the_family_miss_and_never_serves_its_old_entries(self):
        # memcached may evict the version like any item
        for cache_handler in self.cache_handlers:
            with self.subTest(type(cache_handler).__name__):
                _use(cache_handler)
                _things[1] = 'before'
                first_page = list_things(1, 1)
                cache_handler.delete(FAMILY_1 + VERSION_KEY_SUFFIX)
                _things[1] = 'after'

                second_page = list_things(1, 1)

                self.assertNotEqual(first_page['call'], second_page['call'])
                self.assertEqual('after', second_page['value'])
                self.assertEqual(second_page, list_things(1, 1))

    def test_another_handler_on_the_same_server_shares_every_family(self):
        # a second handler is what another process, or the app after a restart, builds
        if not SERVER_CACHE_HANDLER_CLASS_URLS:
            self.skipTest('needs CORE_LIB_TEST_REDIS_URL or CORE_LIB_TEST_MEMCACHED_URL')
        for handler_class, url in SERVER_CACHE_HANDLER_CLASS_URLS:
            with self.subTest(handler_class.__name__):
                first_handler = handler_class(url)
                _use(first_handler)
                page = list_things(1, 1)

                _use(handler_class(url))
                self.assertEqual(page, list_things(1, 1))
                change_things(1, 'after')

                _use(first_handler)
                self.assertEqual('after', list_things(1, 1)['value'])

    def test_a_change_to_one_project_leaves_another_projects_family_cached(self):
        for cache_handler in self.cache_handlers:
            with self.subTest(type(cache_handler).__name__):
                _use(cache_handler)
                _things[1] = 'before'
                _things[OTHER_PROJECT_ID] = 'before'
                list_things(1, 1)
                other_page = list_things(OTHER_PROJECT_ID, 1)

                change_things(1, 'after')
                join_cache_cleanups()  # the cleanup of project 1's previous version has run
                _things[OTHER_PROJECT_ID] = 'after'  # changed outside the family: a cached page keeps showing 'before'

                self.assertEqual(other_page, list_things(OTHER_PROJECT_ID, 1))
                self.assertEqual('after', list_things(1, 1)['value'])

    def test_with_the_server_down_a_family_read_raises_before_its_call_and_a_write_after_it(self):
        # nothing listens on the port; both handlers connect lazily, so no server is needed
        unreachable = {
            'redis': (CacheHandlerRedis('redis://127.0.0.1:{}/0'.format(_unused_port())),
                      redis.exceptions.ConnectionError),
            'memcached': (CacheHandlerMemcached('127.0.0.1:{}'.format(_unused_port())), RuntimeError),
        }
        for name, (cache_handler, error) in unreachable.items():
            with self.subTest(name):
                _use(cache_handler)
                call_before = next(_calls)
                with self.assertRaises(error):
                    list_things(1, 1)
                self.assertEqual(call_before + 1, next(_calls))  # the read never called its function

                with self.assertRaises(error):
                    change_things(1, 'after')
                self.assertEqual('after', _things[1])  # the write did run its function first

    def test_two_stacked_writes_clear_a_single_entry_and_its_family(self):
        for cache_handler in self.cache_handlers:
            with self.subTest(type(cache_handler).__name__):
                _use(cache_handler)
                _things[1] = 'before'
                thing = get_thing(1)
                self.assertEqual(thing, get_thing(1))
                self.assertEqual('before', list_things(1, 1)['value'])

                self.assertEqual('changed', change_thing_and_things(1, 'after'))

                self.assertEqual('after', get_thing(1)['value'])
                self.assertEqual('after', list_things(1, 1)['value'])

    def test_a_read_whose_key_does_not_start_with_its_prefix_is_refused_when_decorating(self):
        # the version goes after the prefix, so a read whose key does not start with it would build a wrong key
        for name, key in {'no key': None, 'a key not starting with its prefix': 'acme_thing_{page}'}.items():
            with self.subTest(name), self.assertRaises(ValueError):
                Cache(key, handler_name=FAMILY_TEST_CACHE, key_prefix=CACHE_KEY_THING_LIST_PREFIX)

    def test_a_write_with_a_family_and_a_key_is_refused_when_decorating(self):
        # the write moves the family and would ignore the key, so the entry the key names would keep its old value
        with self.assertRaises(ValueError):
            Cache(CACHE_KEY_THING_LIST, handler_name=FAMILY_TEST_CACHE, key_prefix=CACHE_KEY_THING_LIST_PREFIX,
                  invalidate=True)
