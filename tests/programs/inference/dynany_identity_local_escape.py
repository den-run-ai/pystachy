# pystachy: dynamic-any
# An int local crosses into Any once and is then read only as a number: its object keeps the
# id() taken at the crossing until the function returns, so no later object takes it (#2143)
from typing import Any
held: list[int] = []
def keep(x: Any) -> None:
    held.append(id(x))
def same(x: Any) -> bool:
    return id(x) == held[0]
def test(n: int) -> None:
    a = n + 5000
    keep(a)
    print(sum(same(n + 5000) for i in range(300000)), a > 0)
test(1)
