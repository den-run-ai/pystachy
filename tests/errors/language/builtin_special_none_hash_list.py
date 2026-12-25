# error: 'list[int]' has no method '__hash__'
# (of a list[int] | None: None's __hash__ answers, a list's is None, which CPython cannot call)
def key(x: list[int] | None) -> int:
    return x.__hash__()


print(key(None))
