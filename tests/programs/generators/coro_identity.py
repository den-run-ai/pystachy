# pystachy: dynamic-any
# A number that a coroutine or generator returns is the object it returned, as a call's result
# is: await of a coroutine and of an __await__ generator, yield from's value and
# StopIteration.value of a manual driver keep the int, float and bool objects (their identity,
# which code reading them as Any values compares with is). Values above 256, which CPython does
# not cache.
from collections.abc import Generator
from typing import Any


async def echo(x: int) -> int:
    return x


async def echo_f(x: float) -> float:
    return x


async def echo_b(x: bool) -> bool:
    return x


class Box:
    def __init__(self, v: int) -> None:
        self.v = v

    def __await__(self) -> Generator[None, None, int]:
        yield
        return self.v


def inner(v: int) -> Generator[int, None, int]:
    yield 1
    return v


def outer(v: int) -> Generator[int, None, None]:
    r = yield from inner(v)
    yield r


async def via_box(b: Box) -> int:
    return await b


async def main() -> None:
    x = int("1000")
    f = float("2.5")
    t = bool(int("1"))
    a: Any = x
    print("int", a is (await echo(x)))
    af: Any = f
    print("float", af is (await echo_f(f)))
    at: Any = t
    print("bool", at is (await echo_b(t)))
    bx = Box(x)
    print("await object", a is (await bx))
    g = outer(x)
    next(g)
    y: Any = next(g)
    print("yield from", a is y)
    c = echo(x)
    try:
        c.send(None)
    except StopIteration as e:
        v: Any = e.value
        print("manual driver", a is v)
    d = via_box(Box(x))
    d.send(None)
    try:
        d.send(None)
    except StopIteration as e:
        w: Any = e.value
        print("nested await", a is w)


co = main()
while True:
    try:
        co.send(None)
    except StopIteration:
        break
