# A generator function that delegates to itself before its first yield: what its yields that do
# not depend on the recursion yield gives its items' type.
def countdown(n):
    if n > 0:
        yield from countdown(n - 1)
    yield n * 10


def pairs(n, tag):
    if n > 0:
        yield from pairs(n - 1, tag)
    yield (tag, n)


for x in countdown(3):
    print(x)
print(list(pairs(2, "p")))
