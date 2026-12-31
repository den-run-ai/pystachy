# pystachy: dynamic-any
# Numbers that coroutines make and return, whose objects they also keep as Any values, compared
# with what await gives after many allocations while the coroutines are suspended: each returned
# number is its object (the identity box that gen.ret keeps in the promise, which the collector
# scans with the frame).
from collections.abc import Generator
from typing import Any

kept: list[Any] = []


class Pause:
    def __await__(self) -> Generator[None, None, None]:
        yield


def churn() -> int:
    total = 0
    for i in range(2000):
        xs = [str(i)] * 8
        total += len(xs) + len({i: xs})
    return total


async def make(n: int) -> int:
    x = int(str(n)) * 3
    seen: Any = x
    kept.append(seen)
    await Pause()
    churn()
    return x


async def make_f(n: int) -> float:
    f = float(str(n)) / 4
    seen: Any = f
    kept.append(seen)
    await Pause()
    churn()
    return f


async def main() -> None:
    same = 0
    for i in range(20):
        r: Any = await make(1000 + i)
        churn()
        if r is kept[-1]:
            same += 1
        g: Any = await make_f(1000 + i)
        if g is kept[-1]:
            same += 1
    print(same, len(kept), churn())


co = main()
while True:
    try:
        co.send(None)
    except StopIteration:
        break
