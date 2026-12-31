def f() -> list[int]:
    out = []
    total = 0
    def add(v: int) -> None:
        nonlocal total
        total += v
        out.append(total)
    for i in range(4):
        add(i)
    return out

print(f())
