# pystachy: dynamic-any
# A task's result that its coroutine made as a new number is one object however often it is read
# (await of the task, result()), also where no name holds it between two reads while many
# allocations run: the box that the first read made, which the coroutine's promise keeps.
import asyncio
from typing import Any


def churn() -> int:
    total = 0
    for i in range(300):
        xs = [str(i)] * 4
        total += len(xs) + len({i: xs})
    return total


async def make(n: int) -> int:
    await asyncio.sleep(0)
    return int(str(n)) * 7


async def make_f(n: int) -> float:
    await asyncio.sleep(0)
    return float(str(n)) / 8


async def maybe(n: int) -> int | None:
    await asyncio.sleep(0)
    return int(str(n)) * 3 if n > 0 else None


async def main() -> None:
    t = asyncio.create_task(make(1000))
    r: Any = await t
    a: Any = t.result()
    print(r is a, a is t.result(), r)
    u = asyncio.create_task(make_f(1000))
    f: Any = await u
    print(f is u.result(), f)
    m = asyncio.create_task(maybe(500))
    o: Any = await m
    print(o is m.result(), o)
    tasks = [asyncio.create_task(make(2000 + i)) for i in range(10)]
    for k in tasks:
        await k
    churn()
    same = 0
    total = 0
    for k in tasks:
        x: Any = k.result()
        churn()
        if x is k.result():
            same += 1
        total += x
    print(same, total, churn())


asyncio.run(main())
