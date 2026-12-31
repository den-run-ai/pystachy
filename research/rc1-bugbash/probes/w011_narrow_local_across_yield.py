def gen(x: int | None):
    if x is not None:
        yield x
        yield x + 1
    else:
        yield -1

print(list(gen(5)), list(gen(None)))
