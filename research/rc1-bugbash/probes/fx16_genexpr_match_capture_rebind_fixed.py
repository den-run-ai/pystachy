def f(v: list[int]) -> list[int]:
    match v:
        case [n, *_]:
            g = (n * i for i in range(3))
            n = 10
            return list(g)
    return [-1]

print(f([2, 9]), f([]))
