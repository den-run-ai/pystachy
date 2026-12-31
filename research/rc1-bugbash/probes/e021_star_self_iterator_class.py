class Cnt:
    def __init__(self, n: int) -> None:
        self.i = 0
        self.n = n
    def __iter__(self) -> "Cnt":
        return self
    def __next__(self) -> int:
        if self.i >= self.n:
            raise StopIteration
        self.i += 1
        return self.i

def f(a: int, b: int, c: int) -> int:
    return a * b * c

print(f(*Cnt(3)))
print(*Cnt(4))
