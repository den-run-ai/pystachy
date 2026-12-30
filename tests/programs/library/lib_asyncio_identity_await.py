# pystachy: dynamic-any
# A number given to a coroutine and returned is the object it was, as CPython's: await of one
# coroutine and through two awaits, for an int and a float, and through gather() and a task's
# result (await of the task, result()).
import asyncio
from typing import Any


async def echo(x: int) -> int:
    await asyncio.sleep(0)
    return x


async def echo_f(x: float) -> float:
    await asyncio.sleep(0)
    return x


async def twice(x: int) -> int:
    return await echo(x)


async def main() -> None:
    x = int("1000")
    a: Any = x
    b: Any = await echo(x)
    print("await", a is b)
    c: Any = await twice(x)
    print("two awaits", a is c)
    f = float("2.5")
    fa: Any = f
    fb: Any = await echo_f(f)
    print("float", fa is fb)
    y = int("2000")
    ya: Any = y
    rs = await asyncio.gather(echo(x), echo(y))
    r0: Any = rs[0]
    r1: Any = rs[1]
    print("gather", r0 is a, r1 is ya)
    t = asyncio.create_task(echo(x))
    ra: Any = await t
    rb: Any = t.result()
    print("task", ra is a, rb is a)


asyncio.run(main())
