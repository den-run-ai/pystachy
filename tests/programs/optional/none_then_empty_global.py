# A module global given None and then, in a function, an empty dict that a store after it types.
cache = None


def get(k):
    global cache
    if cache is None:
        cache = {}
    if k not in cache:
        cache[k] = k * 3
    return cache[k]


print(get(2), get(2), get(5), cache)
