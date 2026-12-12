# pystachy: static
# An unused import enables numeric identity tracking throughout the program.
import tomllib
from typing import Iterator


def echo(n: int) -> int:
    return n


def number() -> int:
    return echo(1234)


def one(x: float) -> Iterator[float]:
    yield x


def observe(items: list[float], x: float) -> None:
    # A NaN can be found only by identity. Appending it must also update the caller's list.
    values = one(x)
    items.append(next(values, 0.0))
    print(items.count(x), items.count(float("nan")))
    print(min(items, key=abs) in items, max(y for y in items) in items)
    print(next(values, x) in items)
