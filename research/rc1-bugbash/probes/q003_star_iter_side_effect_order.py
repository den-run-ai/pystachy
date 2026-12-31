log: list[str] = []

class Src:
    def __iter__(self):
        log.append("iter start")
        yield 10
        log.append("iter mid")
        yield 20
        log.append("iter end")

def mark(v: int) -> int:
    log.append(f"mark{v}")
    return v

def f(a: int, b: int, c: int) -> int:
    return a + b + c

print(f(*Src(), mark(3)), log)
