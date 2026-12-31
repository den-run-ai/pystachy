log: list[str] = []

def t(name: str, v: int) -> int:
    log.append(name)
    return v

def lst() -> list[int]:
    log.append("star")
    return [1]

def f(a: int, b: int = 0, k: int = 0) -> int:
    return a + b + k

print(f(k=t("k", 5), *lst()), log)
