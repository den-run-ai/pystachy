def inner():
    yield 1
    yield 2
    return "r"

def outer():
    v = yield from inner()
    yield v

print(list(outer()))
