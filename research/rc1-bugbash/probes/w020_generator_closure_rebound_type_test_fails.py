def outer() -> list[str]:
    x: int | str = 1
    def gen():
        if isinstance(x, int):
            yield "int"
            yield str(x + 1)
    g = gen()
    out = [next(g)]
    x = "now str"
    try:
        out.append(next(g))
    except TypeError:
        out.append("TypeError")
    return out

print(outer())
