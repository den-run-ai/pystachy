# error: |= on an object of Key, which derives from frozenset, is not supported: CPython rebinds the variable to a new frozenset
class Key(frozenset[int]):
    pass


k = Key([1])
k |= {2}
print(k)
