# Protocol values in a dict are their objects: calls through the dict mutate them, rebinding a key does not
from typing import Protocol


class Counter(Protocol):
    def inc(self) -> int: ...


class C1:
    def __init__(self) -> None:
        self.n = 0

    def inc(self) -> int:
        self.n += 1
        return self.n


class C2:
    def __init__(self) -> None:
        self.hits: list[int] = []

    def inc(self) -> int:
        self.hits.append(len(self.hits))
        return len(self.hits) * 10


reg: dict[str, Counter] = {}
c1 = C1()
c2 = C2()
reg["a"] = c1
reg["b"] = c2
for _ in range(3):
    for k in sorted(reg):
        reg[k].inc()
print(c1.n, c2.hits, reg["a"].inc(), reg["b"].inc())
reg["a"] = C1()
print(reg["a"].inc(), c1.n)
