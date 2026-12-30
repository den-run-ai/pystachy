# error: Key() takes at most one argument, an iterable of its items (as frozenset() does)
class Key(frozenset[int]):
    pass


print(Key([1], [2]))
