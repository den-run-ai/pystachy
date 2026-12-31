# pystachy: dynamic-any
# pystachy: python-int
# A promoting int that a coroutine returns, of any size, is the object it returned: await and
# StopIteration.value of a manual driver keep its identity (coro_identity.py's for ints).
from typing import Any


async def echo(x: int) -> int:
    return x


async def main() -> None:
    big = int("1" + "0" * 30)
    small = int("1000")
    a: Any = big
    print("big", a is (await echo(big)))
    s: Any = small
    print("small", s is (await echo(small)))
    c = echo(big)
    try:
        c.send(None)
    except StopIteration as e:
        v: Any = e.value
        print("manual big", a is v, v == big)


co = main()
try:
    co.send(None)
except StopIteration:
    pass
