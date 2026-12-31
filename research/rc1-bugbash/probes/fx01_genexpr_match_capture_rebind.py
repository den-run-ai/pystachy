def f(v):
    match v:
        case [n, *_]:
            g = (n * i for i in range(3))
            n = 10
            return list(g)
    return []

print(f([2, 9]), f([]))
