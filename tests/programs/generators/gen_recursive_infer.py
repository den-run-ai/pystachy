# A generator function that delegates to itself before its first yield: yield n gives its items' type.
def walk(n):
    if n > 0:
        yield from walk(n - 1)
    yield n


print(list(walk(3)))
