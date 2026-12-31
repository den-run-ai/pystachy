log: list[str] = []

def mk(name: str) -> dict[str, int]:
    log.append(name)
    return {"c": 3}

def lst(name: str) -> list[int]:
    log.append(name)
    return [1, 2]

def f(a: int, b: int, c: int) -> int:
    return a * 100 + b * 10 + c

print(f(*lst("pos"), **mk("kw")), log)
