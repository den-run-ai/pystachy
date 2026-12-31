def f(xs: list[int]) -> list[int]:
    cur: int | None = None
    out = []
    i = 0
    while i < len(xs):
        if cur is None or xs[i] > cur:
            cur = xs[i]
        out.append(cur)
        i += 1
    return out

print(f([3, 1, 4, 1, 5]))
