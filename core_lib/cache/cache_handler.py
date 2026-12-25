import secrets
import threading
from abc import ABC, abstractmethod
from datetime import timedelta

# A family's version is stored in the cache beside its keys: every process reads the same one, and a restart keeps it
VERSION_KEY_SUFFIX = '_VERSION'
# Hex characters in a version: random, so a version is never used twice, and every version has the same length, so
# the keys of one never start with another
VERSION_LENGTH = 10
# The start of a cleanup thread's name, followed by the prefix it deletes: a traceback from the thread names the family
CLEANUP_THREAD_NAME = 'cache family cleanup '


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

    # The prefix every key of a family starts with: `prefix` and the family's version
    def family_prefix(self, prefix: str) -> str:
        version_key = prefix + VERSION_KEY_SUFFIX
        version = self.get(version_key)
        if version is None:
            version = self._new_version(version_key)
        return prefix + version

    # Move a family to a new version: reads move to new keys at once, and a thread deletes the previous version's keys
    def bump(self, prefix: str):
        version_key = prefix + VERSION_KEY_SUFFIX
        previous_version = self.get(version_key)
        self._new_version(version_key)
        if previous_version is not None:  # with no version, the family has no keys to delete
            previous_prefix = prefix + previous_version
            # a daemon: an app that stops does not wait for it, and the keys it leaves go at their expire
            threading.Thread(name=CLEANUP_THREAD_NAME + previous_prefix, target=self.delete_by_prefix,
                             args=(previous_prefix,), daemon=True).start()

    # Store a new random version, kept with no expiry, under `version_key`
    def _new_version(self, version_key: str) -> str:
        version = secrets.token_hex(VERSION_LENGTH // 2)
        self.set(version_key, version, None)
        return version
