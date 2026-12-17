# pystachy: dynamic-any
from typing import Any

log: list[str] = []


def same(a: Any, b: Any) -> bool:
    return a is b


class B:
    def __init__(self, x: int) -> None:
        self.x = x


def left(b: B) -> int:
    log.append("left")
    return b.x


def right(b: B) -> int:
    log.append("right")
    b.x = int("2000")
    return int("4000000000")


def test(b: B) -> None:
    x = b.x
    r = left(b) % right(b)
    print(same(r, x), same(r, b.x), r, log)
    y = b.x % int("4000000000")
    print(same(y, b.x))
    z = (b.x if b.x > 0 else 0) % int("4000000000")
    print(same(z, b.x))


test(B(int("1000")))
