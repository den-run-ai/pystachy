class Cache:
    store = {}
    @classmethod
    def put(cls, k: str, v: int) -> None:
        cls.store[k] = v

Cache.put("a", 1)
Cache().put("b", 2)
print(Cache.store)
