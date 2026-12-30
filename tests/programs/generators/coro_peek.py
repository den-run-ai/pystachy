# lib/_pystachy_coro.py's peek(), which reads what a finished coroutine returned and keeps it
# (asyncio's Task reads its result so, as often as asked), iscoroutine(), which the static type
# decides, and ensure(), which wraps only a coroutine in a task. CPython runs
# tests/coro_reference/coro_oracle.py.
from collections.abc import Generator

try:
    from _pystachy_coro import ensure, iscoroutine, peek, result, step
except ImportError:
    from coro_oracle import ensure, iscoroutine, peek, result, step


class Pause:
    def __await__(self) -> Generator[None, None, None]:
        yield


async def words(n: int) -> list[str]:
    await Pause()
    return [str(i) for i in range(n)]


async def nothing() -> None:
    await Pause()


class Job:
    def __init__(self, label: str) -> None:
        self.label = label


class Loop:
    def __init__(self) -> None:
        self.made = 0

    def create_task(self, coro) -> Job:
        self.made += 1
        coro.close()
        return Job("task " + str(self.made))


c = words(3)
try:
    peek(c)
except RuntimeError as e:
    print("before it starts:", e)
print(step(c), step(c))
print(peek(c), peek(c), peek(c) is peek(c))
print(result(c))
try:
    peek(c)
except RuntimeError as e:
    print("after result():", e)
n = nothing()
while not step(n):
    pass
print(peek(n), peek(n))
w = words(1)
print(iscoroutine(w), iscoroutine(3), iscoroutine("x"), iscoroutine(Job("j")))
loop = Loop()
print(ensure(w, loop).label, loop.made)
j = Job("mine")
print(ensure(j, loop) is j, loop.made)
