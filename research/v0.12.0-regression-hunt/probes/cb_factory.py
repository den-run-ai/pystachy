from typing import Callable
class Counter:
    def __init__(self, start: int) -> None:
        self.n = start
    def bump(self, by: int) -> int:
        self.n += by
        return self.n
def make_callbacks() -> list[Callable[[int], int]]:
    a = Counter(0)
    b = Counter(100)
    return [a.bump, b.bump, a.bump]
cbs = make_callbacks()
print([f(1) for f in cbs], [f(10) for f in cbs])
print(cbs[0] == cbs[2], cbs[0] == cbs[1])
