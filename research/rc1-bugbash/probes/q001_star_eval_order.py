log: list[str] = []

def t(name: str, v: int) -> int:
    log.append(name)
    return v

def lst(name: str) -> list[int]:
    log.append(name)
    return [1, 2]

def f(a: int, b: int, c: int, d: int) -> int:
    return a + b + c + d

print(f(t("a", 1), *lst("star"), t("d", 4)), log)
