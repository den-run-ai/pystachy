# lib/_pystachy_coro.py's step of a coroutine, which asyncio's Task takes: step() sends None and
# tells whether the coroutine finished, throw() throws an exception into it, and result() gives
# what it returned, once. The coroutine may be held anywhere (a list, a field), unlike
# StopIteration.value. CPython runs tests/coro_reference/coro_oracle.py, the same on send(),
# throw() and StopIteration.
from collections.abc import Coroutine, Generator

try:
    from _pystachy_coro import result, step, throw
except ImportError:
    from coro_oracle import result, step, throw


class Pause:
    def __await__(self) -> Generator[None, None, None]:
        yield


async def work(name: str, n: int) -> str:
    for _ in range(n):
        await Pause()
    return name * n


async def guarded() -> str:
    try:
        await Pause()
    except ValueError as e:
        return "handled " + str(e)
    return "not thrown"


async def fails() -> int:
    await Pause()
    raise KeyError("inside")


class Job:
    def __init__(self, c: Coroutine[None, None, str]) -> None:
        self.coro = c

    def run(self) -> str:
        while not step(self.coro):
            pass
        return result(self.coro)


live: list[Coroutine[None, None, str]] = [work("a", 1), work("b", 3), work("c", 2)]
rounds = 0
done: list[str] = []
while len(live) > 0:
    still: list[Coroutine[None, None, str]] = []
    for c in live:
        if step(c):
            done.append(result(c))
        else:
            still.append(c)
    live = still
    rounds += 1
print(rounds, done)
print(Job(work("j", 2)).run())

g = guarded()
print(step(g), throw(g, ValueError("boom")), result(g))

h = work("h", 2)
step(h)
try:
    result(h)
except RuntimeError as e:
    print("RuntimeError", e)
while not step(h):
    pass
print(result(h))
try:
    result(h)
except RuntimeError as e:
    print("RuntimeError", e)
try:
    step(h)
except RuntimeError as e:
    print("RuntimeError", e)

f = fails()
step(f)
try:
    step(f)
except KeyError as e:
    print("KeyError", e)
q = work("q", 1)
try:
    throw(q, OSError("never started"))
except OSError as e:
    print("OSError", e)
