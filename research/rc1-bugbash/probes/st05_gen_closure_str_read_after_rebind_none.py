def outer() -> list[str]:
    x: int | None = 5
    def gen():
        if x is not None:
            yield "a"
            yield str(x)
    g = gen()
    out = [next(g)]
    x = None
    out.append(next(g))
    return out

print(outer())
