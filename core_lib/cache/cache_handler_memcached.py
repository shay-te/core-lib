import datetime
import json
import time
from urllib.parse import unquote

# `_Host` is python-memcached's connection to one server; its own `get_stats` sends commands through it the same way
from memcache import Client, _Host
from core_lib.cache.cache_handler import CacheHandler

# memcached cannot match keys, so a prefix delete lists every key (`hash` visits each item once, unlike an LRU walk)
METADUMP_COMMAND = 'lru_crawler metadump hash'
METADUMP_KEY_FIELD = 'key='
METADUMP_END = 'END'
# The crawler serves one request at a time; another one in progress answers BUSY
METADUMP_BUSY = 'BUSY'
METADUMP_BUSY_RETRIES = 50
METADUMP_BUSY_WAIT_SECONDS = 0.1


class CacheHandlerMemcached(CacheHandler):
    def __init__(self, url: str):
        self.memcached_client = Client([url])

    def get(self, key):
        value = self.memcached_client.get(key)
        return json.loads(value) if value else None

    def set(self, key: str, value, expire: datetime.timedelta):
        if isinstance(value, (dict, list, int, str)):
            self.memcached_client.set(key, json.dumps(value), time=expire.total_seconds() if expire else 0)
        else:
            raise ValueError(f'result must be of type `dict` or `list`. got `{type(value)}`')

    def delete(self, key: str):
        self.memcached_client.delete(key)

    def delete_by_prefix(self, prefix: str):
        for server in self.memcached_client.servers:
            if server.connect():
                # the whole dump is read first: a delete sent on the same connection mid-dump would mix the replies
                for key in _dump_keys(server):
                    if key.startswith(prefix):
                        self.memcached_client.delete(key)

    def flush_all(self):
        self.memcached_client.flush_all()


def _dump_keys(server: _Host) -> list:
    for _ in range(METADUMP_BUSY_RETRIES):
        server.send_cmd(METADUMP_COMMAND)
        line = server.readline().decode()
        if not line.startswith(METADUMP_BUSY):
            return _read_keys(server, line)
        time.sleep(METADUMP_BUSY_WAIT_SECONDS)
    raise RuntimeError(f'memcached answered `{METADUMP_BUSY}` to `{METADUMP_COMMAND}` {METADUMP_BUSY_RETRIES} times')


def _read_keys(server: _Host, line: str) -> list:
    # each line is `key=<uri encoded key> exp=... la=... ...`, and the dump ends with `END`
    keys = []
    while line != METADUMP_END:
        if not line.startswith(METADUMP_KEY_FIELD):
            raise RuntimeError(f'memcached refused `{METADUMP_COMMAND}`: `{line}`')
        keys.append(unquote(line.split(' ', 1)[0][len(METADUMP_KEY_FIELD):]))
        line = server.readline().decode()
    return keys
