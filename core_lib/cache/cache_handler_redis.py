import json
from datetime import timedelta

import redis

from core_lib.cache.cache_handler import CacheHandler

# Characters a Redis MATCH pattern reads as glob syntax; a prefix escapes them to match them literally
REDIS_GLOB_SPECIAL_CHARACTERS = '\\*?[]'


class CacheHandlerRedis(CacheHandler):
    def __init__(self, url: str):
        self.redis_client = redis.from_url(url)

    def get(self, key):
        value = self.redis_client.get(key)
        return json.loads(value) if value else None

    def set(self, key: str, value, expire: timedelta):
        if isinstance(value, (dict, list, int, str)):
            self.redis_client.set(key, json.dumps(value), ex=expire if expire else -1)
        else:
            raise ValueError(f'result must be of type `dict` or `list`. got `{type(value)}`')

    def delete(self, key: str):
        self.redis_client.delete(key)

    def delete_by_prefix(self, prefix: str):
        # SCAN walks the keys in batches without blocking the server, as KEYS would
        matched_keys = list(self.redis_client.scan_iter(match=_escape_glob(prefix) + '*'))
        if matched_keys:
            self.redis_client.delete(*matched_keys)

    def flush_all(self):
        self.redis_client.flushall()


def _escape_glob(text: str) -> str:
    return ''.join('\\' + character if character in REDIS_GLOB_SPECIAL_CHARACTERS else character for character in text)
