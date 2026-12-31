def f(n: int) -> list[str]:
    a: int | None = 1
    b: int | None = None
    out = []
    for _ in range(n):
        a, b = b, a
        out.append(f"{a}/{b}")
    return out

print(f(4))
