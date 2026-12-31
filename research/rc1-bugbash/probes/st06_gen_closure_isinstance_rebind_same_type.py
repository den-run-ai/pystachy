def outer() -> list[str]:
    x: int | str = "s"
    def gen():
        if isinstance(x, str):
            yield x.upper()
            yield x.lower()
    g = gen()
    out = [next(g)]
    x = "NEW"
    out.append(next(g))
    return out

print(outer())
