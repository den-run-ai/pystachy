class Bad:
    def __init__(self) -> None:
        self.n = 0
    def __iter__(self) -> "Bad":
        return self
    def __next__(self) -> int:
        self.n += 1
        if self.n > 2:
            raise ValueError("bad next")
        return self.n

def f(a: int, b: int, c: int) -> int:
    return a + b + c

try:
    print(f(*Bad()))
except ValueError as e:
    print("ValueError", e)
