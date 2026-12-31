def f(x: int) -> tuple[list[int], int]:
    ys = [x for x in range(3)]
    return ys, x

print(f(99))
