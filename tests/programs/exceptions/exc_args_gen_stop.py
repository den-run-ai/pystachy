# pystachy: dynamic-any
# The StopIteration that next(), send() or throw() raises as its step finishes a generator holds
# what the generator returned, as CPython's StopIteration(value): e.args is (value,) and e.value
# the value; () and None where it returned None, and for an already finished generator or an
# exhausted iterator. A coroutine's send() keeps a list it returns so too, and so does throw()
# into one that then returns; a StopAsyncIteration keeps its own args. The returned list is
# made in the generator and held only by the run time until the StopIteration takes it.
from collections.abc import Coroutine, Generator
from typing import Any


def answer() -> Generator[int, int, int]:
    got = yield 1
    return got + 41


def fresh(n: int) -> Generator[int, None, list[int]]:
    yield n
    return [n, n + 1, n + 2]


def caught() -> Generator[int, None, str]:
    try:
        yield 1
    except ValueError:
        return "caught"
    return "never"


def nothing() -> Generator[int, None, None]:
    yield 1


def maybe(flag: bool) -> Generator[int, None, str | None]:
    yield 1
    return "some" if flag else None


async def items() -> list[int]:
    return [1, 2]


async def counted() -> int:
    return 5


async def silent() -> None:
    return None


class Pause:
    def __await__(self) -> Generator[None, None, None]:
        yield


async def recovers() -> list[int]:
    try:
        await Pause()
    except ValueError:
        return [3]
    return []


class Countdown:
    def __init__(self) -> None:
        self.n = 1

    def __aiter__(self) -> "Countdown":
        return self

    async def __anext__(self) -> int:
        if self.n == 0:
            raise StopAsyncIteration("done")
        self.n -= 1
        return self.n


async def drain() -> None:
    cd = Countdown()
    try:
        while True:
            await cd.__anext__()
    except StopAsyncIteration as e:
        print("StopAsyncIteration", e.args)


def show(label: str, e: StopIteration) -> None:
    print(label, e.args, e.value)


g = answer()
next(g)
try:
    g.send(1)
except StopIteration as e:
    show("send", e)
try:
    next(g)
except StopIteration as e:
    show("finished", e)
f = fresh(5)
next(f)
try:
    next(f)
except StopIteration as e:
    show("fresh list", e)
h = caught()
next(h)
try:
    h.throw(ValueError("x"))
except StopIteration as e:
    show("throw", e)
n = nothing()
next(n)
try:
    next(n)
except StopIteration as e:
    show("None", e)
for flag in [True, False]:
    m = maybe(flag)
    next(m)
    try:
        next(m)
    except StopIteration as e:
        show(f"maybe {flag}", e)
empty: list[int] = []
try:
    next(iter(empty))
except StopIteration as e:
    show("iterator", e)
c: Coroutine[None, None, list[int]] = items()
try:
    c.send(None)
except StopIteration as e:
    show("coroutine", e)
k: Coroutine[None, None, int] = counted()
try:
    k.send(None)
except StopIteration as e:
    show("coroutine int", e)
z: Coroutine[None, None, None] = silent()
try:
    z.send(None)
except StopIteration as e:
    show("coroutine None", e)
r: Coroutine[None, None, list[int]] = recovers()
r.send(None)
try:
    r.throw(ValueError("x"))
except StopIteration as e:
    show("coroutine throw", e)
dr: Coroutine[None, None, None] = drain()
try:
    dr.send(None)
except StopIteration as e:
    show("drain", e)
d: Any = answer()
print("Any", next(d))
try:
    d.send(2)
except StopIteration as e:
    show("Any send", e)
a: Any = fresh(7)
next(a)
try:
    next(a)
except StopIteration as e:
    show("Any next", e)
try:
    raise StopIteration(7, 8)
except StopIteration as e:
    show("raised", e)
try:
    raise ValueError("v")
except Exception as e:
    try:
        print(e.value)
    except AttributeError as x:
        print("AttributeError:", x)
