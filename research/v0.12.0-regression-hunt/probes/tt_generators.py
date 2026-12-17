import tomllib

from typing import Iterator
def squares(n: int) -> Iterator[int]:
    for i in range(n):
        yield i * i
def running(xs: list[float]) -> Iterator[float]:
    t = 0.0
    for x in xs:
        t += x
        yield t
print(list(squares(6)), list(running([0.5, 1.5, 2.0])), sum(squares(100)))
g = squares(3)
print(next(g), next(g), next(g, -1), next(g, -1))
print(str(list(squares(4))))
