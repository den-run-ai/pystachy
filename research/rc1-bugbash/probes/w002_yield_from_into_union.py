def inner():
    yield 1
    return "done"

def outer():
    r: int | str = 0
    r = yield from inner()
    yield 2
    print("r =", r)

print(list(outer()))
