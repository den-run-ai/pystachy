# pystachy: dynamic-any
# A task's result is the object its coroutine returned, as often as it is read (await of the task,
# result()), also after many allocations (the identity box that the coroutine's promise keeps
# while the task holds it, as CPython's task holds its result): numbers that the coroutines made
# and kept as Any values.
import asyncio
from typing import Any

kept: list[Any] = []


def churn() -> int:
    total = 0
    for i in range(2000):
        xs = [str(i)] * 8
        total += len(xs) + len({i: xs})
    return total


async def make(n: int) -> int:
    x = int(str(n)) * 7
    seen: Any = x
    kept.append(seen)
    await asyncio.sleep(0)
    return x


async def main() -> None:
    t1 = asyncio.create_task(make(1000))
    t2 = asyncio.create_task(make(2000))
    r1: Any = await t1
    r2: Any = await t2
    print(churn())
    a: Any = t1.result()
    b: Any = t1.result()
    c: Any = t2.result()
    print(r1 is kept[0], a is kept[0], a is b, c is kept[1], r2 is c)


asyncio.run(main())
