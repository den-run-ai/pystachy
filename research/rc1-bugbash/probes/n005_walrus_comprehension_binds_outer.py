def f() -> tuple[list[int], int]:
    y = 0
    vals = [y := x * 2 for x in range(4)]
    return vals, y

print(f())
