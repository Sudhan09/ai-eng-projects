from aiofetch.cache import TTLCache


def test_the_least_recently_used_entry_goes_first():
    cache: TTLCache[str, int] = TTLCache(2, ttl=60)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.get("a")  # a is now the most recently used
    cache.put("c", 3)
    assert (cache.get("a"), cache.get("b"), cache.get("c")) == (1, None, 3)
    assert cache.evictions == 1
