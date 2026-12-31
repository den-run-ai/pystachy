def f() -> list[int]:
    y: int | None = 3
    if y is not None:
        g = (y + i for i in range(2))
        y = 100
        return list(g)
    return [-1]

print(f())
