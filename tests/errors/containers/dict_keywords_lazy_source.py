# error: dict() of an iterator and keyword arguments that are not constants is not supported
# CPython evaluates dict()'s keyword arguments before it takes an iterator's items; this takes
# the items first, so only constant keywords may follow an iterator source
keys = ["x"]
vals = [1]


def more():
    keys.append("y")
    return 5


print(dict(zip(keys, vals), extra=more()))
