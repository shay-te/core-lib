import os
import shutil
import tempfile
import threading
import unittest

from omegaconf import OmegaConf

from core_lib.cache.cache_handler import CLEANUP_THREAD_NAME
from core_lib.cache.cache_handler_memcached import CacheHandlerMemcached
from core_lib.cache.cache_handler_ram import CacheHandlerRam
from core_lib.cache.cache_handler_redis import CacheHandlerRedis
from core_lib.connection.mongodb_connection_factory import MongoDBConnectionFactory
from core_lib.connection.sql_alchemy_connection_factory import SqlAlchemyConnectionFactory
import mongomock

# Redis and memcached take part in a cache test when these name THROWAWAY servers: every case empties them
SERVER_CACHE_HANDLER_CLASS_URLS = [
    (handler_class, url) for handler_class, url in (
        (CacheHandlerRedis, os.environ.get('CORE_LIB_TEST_REDIS_URL')),
        (CacheHandlerMemcached, os.environ.get('CORE_LIB_TEST_MEMCACHED_URL')),
    ) if url
]


def _connect_to_sqlite(url: dict):
    conf = {
        'create_db': True,
        'log_queries': False,
        'session': {'pool_recycle': 3600, 'pool_pre_ping': False},
        'url': url,
    }
    return SqlAlchemyConnectionFactory(OmegaConf.create(conf))


def connect_to_mem_db():
    return _connect_to_sqlite({'protocol': 'sqlite'})


def join_cache_cleanups():
    # waits for every thread `CacheHandler.bump` started to delete a family's previous version
    for thread in threading.enumerate():
        if thread.name.startswith(CLEANUP_THREAD_NAME):
            thread.join()


def new_cache_handlers(test_case: unittest.TestCase) -> list:
    # RAM, and the servers named above, emptied now and when the test ends
    test_case.addCleanup(join_cache_cleanups)  # so no cleanup runs on into the next test
    cache_handlers = [CacheHandlerRam()]
    cache_handlers += [handler_class(url) for handler_class, url in SERVER_CACHE_HANDLER_CLASS_URLS]
    for cache_handler in cache_handlers:
        cache_handler.flush_all()
        test_case.addCleanup(cache_handler.flush_all)
    return cache_handlers


def connect_to_file_db(test_case: unittest.TestCase, file_path: str = None):
    # A sqlite FILE, removed when the test ends: unlike `sqlite://`, every thread sees one database and pool
    # events fire. Pass `file_path` for a second factory on the same file; `build_url` wants it relative.
    if file_path is None:
        directory = tempfile.mkdtemp()
        test_case.addCleanup(shutil.rmtree, directory, True)
        file_path = os.path.relpath(os.path.join(directory, 'test.db'))
    factory = _connect_to_sqlite({'protocol': 'sqlite', 'file': file_path})
    test_case.addCleanup(factory.engine.dispose)
    test_case.addCleanup(factory.connection.close)
    return factory


@mongomock.patch(servers=(('server.example.com', 27017), ))
def connect_to_mongo():
    conf = {
            'url': {
                'host': 'server.example.com',
                'port': 27017
            }
    }
    return MongoDBConnectionFactory(OmegaConf.create(conf))
