from functools import cached_property

class Data:
    def __init__(self, n: int) -> None:
        self.n = n
        self.calls = 0
    @cached_property
    def total(self) -> int:
        self.calls += 1
        return sum(range(self.n))

d = Data(5)
print(d.total, d.total, d.calls)
