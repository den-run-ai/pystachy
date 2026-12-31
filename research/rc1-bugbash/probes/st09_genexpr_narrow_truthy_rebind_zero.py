def f() -> list[int]:
    k: int | None = 2
    if k:
        g = (i * k for i in range(3))
        k = 0
        try:
            return list(g)
        except TypeError:
            return [-1]
    return []

print(f())
