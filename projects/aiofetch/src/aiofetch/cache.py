"""A bounded cache: at most `maxsize` answers, each kept for at most `ttl` seconds."""

import time
from collections import OrderedDict
from collections.abc import Callable, Hashable


class TTLCache[K: Hashable, V]:
    """Least recently used goes first when full; anything older than `ttl` is a miss."""

    def __init__(
        self, maxsize: int, ttl: float, *, clock: Callable[[], float] = time.monotonic
    ) -> None:
        if maxsize < 1 or ttl <= 0:
            raise ValueError("a cache needs maxsize >= 1 and ttl > 0")
        self.maxsize = maxsize
        self.ttl = ttl
        self.clock = clock
        self.data: OrderedDict[K, tuple[float, V]] = OrderedDict()  # key -> (stored at, value)
        self.hits = 0
        self.misses = 0
        self.evictions = 0

    def __len__(self) -> int:
        return len(self.data)

    def get(self, key: K) -> V | None:
        """The live value for `key`, or None. A stale entry is dropped on the way."""
        entry = self.data.get(key)
        if entry is None or self.clock() - entry[0] >= self.ttl:
            self.data.pop(key, None)
            self.misses += 1
            return None
        self.data.move_to_end(key)  # most recently used goes to the back
        self.hits += 1
        return entry[1]

    def put(self, key: K, value: V) -> None:
        self.data[key] = (self.clock(), value)
        self.data.move_to_end(key)
        while len(self.data) > self.maxsize:
            self.data.popitem(last=False)  # the front is the least recently used
            self.evictions += 1
