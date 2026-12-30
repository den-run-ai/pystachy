# The value a finished coroutine returned stays in its frame, which the collector scans, from the
# step that finished it until result() takes it: here fresh lists of strs, kept while the program
# allocates (run under PYSTACHY_GC_STRESS_PROGRAM=1 too), then taken, after which the frame keeps
# nothing of them. CPython runs tests/coro_reference/coro_oracle.py.
from collections.abc import Coroutine, Generator

try:
    from _pystachy_coro import result, step
except ImportError:
    from coro_oracle import result, step


class Pause:
    def __await__(self) -> Generator[None, None, None]:
        yield


async def build(i: int) -> list[str]:
    await Pause()
    words = [str(i) * (k + 1) for k in range(3)]
    await Pause()
    words.append("end" + str(i))
    return words


def churn(n: int) -> int:
    junk: list[list[str]] = []
    for k in range(n):
        junk.append([str(k)] * 8)
    return len(junk)


coros: list[Coroutine[None, None, list[str]]] = [build(i) for i in range(5)]
finished: list[Coroutine[None, None, list[str]]] = []
live = list(coros)
while len(live) > 0:
    still: list[Coroutine[None, None, list[str]]] = []
    for c in live:
        if step(c):
            finished.append(c)
        else:
            still.append(c)
        churn(300)
    live = still
churn(3000)
for c in finished:
    print(result(c))
