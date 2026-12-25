import math
from datetime import timedelta, datetime, timezone
from functools import partial, wraps
from typing import Callable, Union
import parsedatetime
from core_lib.cache.cache_handler import CacheHandler, VERSION_LENGTH

from core_lib.core_lib import CoreLib
from core_lib.helpers.func_utils import build_function_key


parse_datetime_calendar = parsedatetime.Calendar()


def parse(d_time: str) -> datetime:
    result_datetime, result = parse_datetime_calendar.parseDT(d_time)
    if result == 0:
        raise ValueError('Unable to parse time expression `{}`'.format(d_time))
    result_utc_datetime = datetime.fromtimestamp(result_datetime.timestamp(), tz=timezone.utc).replace(tzinfo=None)
    return result_utc_datetime


def _parse_datetime(expire: str) -> timedelta:
    # `parse` counts from the clock's whole second, so the raw difference falls short of the time written by up to
    # a second ('1 hour' gives 3599.98 s); rounding up gives back exactly what was written
    return timedelta(seconds=math.ceil((parse(expire) - datetime.utcnow()).total_seconds()))


def _get_expire(expire) -> timedelta:
    # validate expire BEFORE USE, in a reason to promote errors to startup time
    if expire and isinstance(expire, str):
        return _parse_datetime(expire)  # Will raise an error on wrong expression
    return expire


class Cache(object):

    # key: The key used to store the value with, when no key specified the function.__qualname__ is used
    # expire: period of time when the value is expired, string will be parse `parsedatetime` and then now-parsed_result
    # invalidate : remove the value from the cache using the key
    # handler: what name to use to get the correct `CacheHandler`
    # key_prefix: names a family of keys: a read's `key` starts with it, a write (`invalidate`) clears them all
    def __init__(
        self,
        key: str = None,
        max_key_length: int = 250,
        expire: Union[timedelta, str] = None,
        invalidate: bool = False,
        handler_name: str = None,
        cache_empty_result: bool = True,
        key_prefix: str = None,
    ):
        if key_prefix and not invalidate and not (key or '').startswith(key_prefix):
            raise ValueError(f'`key` `{key}` must start with `key_prefix` `{key_prefix}`')
        if key_prefix and invalidate and key:
            raise ValueError(f'a write with `key_prefix` moves the whole family and takes no `key`: `{key}`')
        self.key = key
        self.key_prefix = key_prefix
        # a family key leaves room for the version, so the version is never cut
        self.max_key_length = max_key_length - VERSION_LENGTH if key_prefix else max_key_length
        self.invalidate = invalidate
        self.handler_name = handler_name
        self.expire = _get_expire(expire)
        self.cache_empty_result = cache_empty_result

    def __call__(self, func: Callable):
        @wraps(func)
        def __wrapper(*args, **kwargs):
            cache_handler: CacheHandler = CoreLib.cache_registry.get(self.handler_name)
            if not cache_handler:
                raise ValueError(f'CacheHandler by name {self.handler_name} was not found in `CoreLib.cache_registry`')
            scope = CoreLib.transaction_scope_registry.get()

            if self.invalidate:
                # the key is built before the call, which may change its arguments
                key = self._build_key(self.key_prefix or self.key, func, args, kwargs)
                invalidate = cache_handler.bump if self.key_prefix else cache_handler.delete
                result = func(*args, **kwargs)  # an exception here leaves the cache as it was
                if scope is None:
                    invalidate(key)
                else:
                    scope.on_commit.append(partial(invalidate, key))  # after the commit; dropped on rollback
                return result

            if scope is not None:
                # the cache may hold rows from before this transaction, and its own rows are not committed yet
                return func(*args, **kwargs)

            key = self._build_key(self.key, func, args, kwargs)
            if self.key_prefix:
                # the version is read before the call, so a result computed during a write stays under the old version
                family = self._build_key(self.key_prefix, func, args, kwargs)
                key = cache_handler.family_prefix(family) + key[len(family):]
            result = cache_handler.get(key)
            if result is None:
                result = func(*args, **kwargs)
                if (self.cache_empty_result and result is not None) or result:
                    cache_handler.set(key, result, self.expire)
            return result

        return __wrapper

    def _build_key(self, template: str, func: Callable, args: tuple, kwargs: dict) -> str:
        return build_function_key(template, func, *args, **kwargs)[:self.max_key_length].replace(' ', '_')
