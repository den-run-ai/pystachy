def outer() -> list[str]:
    s: str | None = "abc"
    def gen():
        if s:
            yield "first"
            yield s + "!"
    g = gen()
    out = [next(g)]
    s = ""
    try:
        out.append(next(g))
    except TypeError:
        out.append("TypeError")
    return out

print(outer())
