# Documented deviation (#490): in a program that reads an exception's args, the StopIteration that
# next(), send() or throw() raises as a generator returns a value other than None, or that send()
# raises as a coroutine returns one other than a number, a bool or a str (from send() or
# throw()), has args that raise NotImplementedError where they are read: Pystachy does not keep the
# value there, where CPython's args are (value,). A generator or coroutine that returns None, an
# already finished generator and an exhausted iterator give (), as CPython's do; yield from gives
# the value, and the args of a StopAsyncIteration are its own.
from collections.abc import Coroutine, Generator


def answer() -> Generator[int, int, int]:
    got = yield 1
    return got + 41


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


async def word() -> str:
    return "w"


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
    try:
        print(label, e.args)
    except NotImplementedError as n:
        print(label, "NotImplementedError:", n)


def outer() -> Generator[int, None, None]:
    r = yield from caught()
    print("yield from gives", r)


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
w: Coroutine[None, None, str] = word()
try:
    w.send(None)
except StopIteration as e:
    show("coroutine str", e)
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
d: Coroutine[None, None, None] = drain()
try:
    d.send(None)
except StopIteration as e:
    show("drain", e)
o = outer()
next(o)
try:
    next(o)
except StopIteration as e:
    show("outer", e)
