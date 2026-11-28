"""@Cache(..., invalidate=True, is_key_prefix=True) removes every cached value whose key starts with the rendered
key, after the call, only when the call succeeds, and inside a @Transaction() only once it commits."""
import itertools
import unittest

from core_lib.cache.cache_decorator import Cache
from core_lib.cache.cache_handler_ram import CacheHandlerRam
from core_lib.connection.transaction_decorator import Transaction
from core_lib.core_lib import CoreLib
from tests.test_data.test_utils import connect_to_mem_db
from tests.test_data.transaction_widget import TransactionWidget
from tests.test_data.transaction_widget_data_access import TransactionWidgetDataAccess

KEY_PREFIX_TEST_CACHE = 'core_lib_test_key_prefix_cache'
# The family's prefix ends with a separator, and every key of the family is built from it
CACHE_KEY_THING_LIST_PREFIX = 'acme_thing_list_{project_id}_'
CACHE_KEY_THING_LIST = CACHE_KEY_THING_LIST_PREFIX + '{page}'
CACHE_KEY_THING = 'acme_thing_{project_id}'
CACHE_KEY_LABEL_PREFIX = 'acme_label_{name}_'
CACHE_KEY_LABEL = CACHE_KEY_LABEL_PREFIX + '{page}'
WIDGET_GROUP_ID = 5
LONG_NAME = 'w' * 300

_calls = itertools.count(1)


@Cache(CACHE_KEY_THING_LIST, handler_name=KEY_PREFIX_TEST_CACHE)
def list_things(project_id: int, page: int) -> dict:
    return {'project_id': project_id, 'page': page, 'call': next(_calls)}


@Cache(CACHE_KEY_THING, handler_name=KEY_PREFIX_TEST_CACHE)
def get_thing(project_id: int) -> dict:
    return {'project_id': project_id, 'call': next(_calls)}


@Cache(CACHE_KEY_LABEL, handler_name=KEY_PREFIX_TEST_CACHE)
def list_labels(name: str, page: int) -> dict:
    return {'name': name, 'page': page, 'call': next(_calls)}


@Cache(CACHE_KEY_THING_LIST_PREFIX, handler_name=KEY_PREFIX_TEST_CACHE, invalidate=True, is_key_prefix=True)
def change_things(project_id: int) -> str:
    return 'changed'


@Cache(CACHE_KEY_THING_LIST_PREFIX, handler_name=KEY_PREFIX_TEST_CACHE, invalidate=True, is_key_prefix=True)
def fail_to_change_things(project_id: int):
    raise RuntimeError('the change failed')


@Cache(CACHE_KEY_THING_LIST, handler_name=KEY_PREFIX_TEST_CACHE, invalidate=True)
def change_one_page(project_id: int, page: int):
    pass


@Cache(CACHE_KEY_LABEL_PREFIX, handler_name=KEY_PREFIX_TEST_CACHE, invalidate=True, is_key_prefix=True)
def change_labels(name: str):
    pass


def _cached(key: str):
    return CoreLib.cache_registry.get(KEY_PREFIX_TEST_CACHE).get(key)


class TestCacheKeyPrefix(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        CoreLib.cache_registry.register(KEY_PREFIX_TEST_CACHE, CacheHandlerRam())

    @classmethod
    def tearDownClass(cls):
        CoreLib.cache_registry.unregister(KEY_PREFIX_TEST_CACHE)

    def setUp(self):
        CoreLib.cache_registry.get(KEY_PREFIX_TEST_CACHE).flush_all()

    def test_every_page_of_the_family_is_removed_and_read_again(self):
        first_pages = [list_things(1, page) for page in range(1, 4)]

        self.assertEqual('changed', change_things(1))

        for page in range(1, 4):
            self.assertIsNone(_cached(f'acme_thing_list_1_{page}'))
        second_pages = [list_things(1, page) for page in range(1, 4)]
        for first_page, second_page in zip(first_pages, second_pages):
            self.assertNotEqual(first_page['call'], second_page['call'])

    def test_a_project_whose_id_starts_with_the_same_digits_is_kept(self):
        list_things(1, 1)
        project_17_page = list_things(17, 1)
        project_10_page = list_things(10, 3)

        change_things(1)

        self.assertIsNone(_cached('acme_thing_list_1_1'))
        self.assertEqual(project_17_page, _cached('acme_thing_list_17_1'))
        self.assertEqual(project_10_page, _cached('acme_thing_list_10_3'))

    def test_another_family_of_the_same_project_is_kept(self):
        thing = get_thing(1)
        list_things(1, 1)

        change_things(1)

        self.assertEqual(thing, _cached('acme_thing_1'))
        self.assertIsNone(_cached('acme_thing_list_1_1'))

    def test_an_exact_invalidation_still_removes_only_its_own_key(self):
        list_things(1, 1)
        second_page = list_things(1, 2)

        change_one_page(1, 1)

        self.assertIsNone(_cached('acme_thing_list_1_1'))
        self.assertEqual(second_page, _cached('acme_thing_list_1_2'))

    def test_a_failed_change_removes_nothing(self):
        page = list_things(1, 1)

        with self.assertRaises(RuntimeError):
            fail_to_change_things(1)

        self.assertEqual(page, _cached('acme_thing_list_1_1'))

    def test_an_empty_parameter_clears_the_family_rendered_with_the_empty_marker(self):
        empty_project_page = list_things(0, 1)
        project_1_page = list_things(1, 1)
        self.assertEqual(empty_project_page, _cached('acme_thing_list_!Eproject_idE!_1'))

        change_things(0)

        self.assertIsNone(_cached('acme_thing_list_!Eproject_idE!_1'))
        self.assertEqual(project_1_page, _cached('acme_thing_list_1_1'))

    def test_spaces_in_a_parameter_are_replaced_in_the_prefix_as_in_the_keys(self):
        list_labels('red widget', 1)
        other_label_page = list_labels('red', 1)

        change_labels('red widget')

        self.assertIsNone(_cached('acme_label_red_widget_1'))
        self.assertEqual(other_label_page, _cached('acme_label_red_1'))

    def test_a_key_cut_at_its_maximum_length_is_still_removed_by_its_prefix(self):
        list_labels(LONG_NAME, 1)
        cut_key = ('acme_label_' + LONG_NAME)[:250]
        self.assertIsNotNone(_cached(cut_key))

        change_labels(LONG_NAME)

        self.assertIsNone(_cached(cut_key))

    def test_a_prefix_without_invalidate_is_refused_when_decorating(self):
        with self.assertRaises(ValueError):
            Cache(CACHE_KEY_THING_LIST_PREFIX, handler_name=KEY_PREFIX_TEST_CACHE, is_key_prefix=True)

    def test_inside_a_transaction_the_family_is_removed_only_after_the_commit(self):
        transaction_widget_data_access = self._widget_data_access()
        page = list_things(1, 1)
        cached_inside = []

        @Transaction()
        def write_then_change():
            transaction_widget_data_access.create(_widget('acme'))
            change_things(1)
            cached_inside.append(_cached('acme_thing_list_1_1'))

        write_then_change()

        self.assertEqual([page], cached_inside)
        self.assertIsNone(_cached('acme_thing_list_1_1'))
        self.assertEqual(1, transaction_widget_data_access.count_all())

    def test_a_rolled_back_transaction_removes_nothing(self):
        transaction_widget_data_access = self._widget_data_access()
        page = list_things(1, 1)

        @Transaction()
        def write_change_then_fail():
            transaction_widget_data_access.create(_widget('acme'))
            change_things(1)
            raise RuntimeError('roll back')

        with self.assertRaises(RuntimeError):
            write_change_then_fail()

        self.assertEqual(page, _cached('acme_thing_list_1_1'))
        self.assertEqual(0, transaction_widget_data_access.count_all())

    def _widget_data_access(self) -> TransactionWidgetDataAccess:
        factory = connect_to_mem_db()
        self.addCleanup(factory.engine.dispose)
        return TransactionWidgetDataAccess(factory)


def _widget(name: str) -> dict:
    return {TransactionWidget.group_id.key: WIDGET_GROUP_ID, TransactionWidget.name.key: name}
