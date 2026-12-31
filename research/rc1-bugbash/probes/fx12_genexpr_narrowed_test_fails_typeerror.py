def f():
    y: int | None = 3
    if y is not None:
        g = (y + i for i in range(2))
        y = None
        try:
            return list(g)
        except TypeError:
            return "TypeError"
    return "none"

print(f())
