from abc import ABC, abstractmethod
from datetime import timedelta


class CacheHandler(ABC):

    # Fetch data from cache using the `key`, returns None when no value was found
    @abstractmethod
    def get(self, key):
        pass

    # Store the `value` to cache by the `key`.
    # None `expire` will tell the storage to hold the value "forever" or after the designated period expires
    @abstractmethod
    def set(self, key: str, value, expire: timedelta):
        pass

    # Remove the value from the cache using the `key`
    @abstractmethod
    def delete(self, key: str):
        pass

    # Remove every value whose key starts with `prefix`
    @abstractmethod
    def delete_by_prefix(self, prefix: str):
        pass

    # Empty the cache
    @abstractmethod
    def flush_all(self):
        pass
