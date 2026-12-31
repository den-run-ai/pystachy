def outer():
    x = 5
    def gen():
        if x > 0:
            yield x
            yield x * 10
    g = gen()
    first = next(g)
    x = 7
    second = next(g)
    return first, second

print(outer())
