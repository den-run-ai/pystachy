log: list[str] = []

def g(x: int) -> int:
    log.append(f"g{x}")
    return x * 2

def h() -> int:
    log.append("h")
    return 0

def f(a: int, b: int, c: int) -> int:
    return a + b + c

print(f(*map(g, [1, 2]), h()), log)
