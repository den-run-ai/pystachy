def walk(n):
    if n == 0:
        yield 0
        return
    yield n
    yield from walk(n - 1)

print(sum(walk(400)))
