def outer() -> list[int]:
    x: int | None = 5
    def gen():
        if x:
            yield 1
            yield x + 1
    g = gen()
    out = [next(g)]
    x = 0
    try:
        out.append(next(g))
    except TypeError:
        out.append(-99)
    return out

print(outer())
