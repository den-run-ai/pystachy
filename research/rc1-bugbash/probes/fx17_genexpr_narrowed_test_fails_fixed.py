def f() -> list[int]:
    y: int | None = 3
    if y is not None:
        g = (y + i for i in range(2))
        y = None
        try:
            return list(g)
        except TypeError:
            return [-99]
    return [-1]

print(f())
